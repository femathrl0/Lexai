"""Promoção e rollback de modelos no registro do MLflow (manual: "Só o Eng. de ML e a Curadoria, juntos, promovem").

    python -m treino.promover classificador_tipo_fase 3 --para aprovado --por "Felipe"
    python -m treino.promover classificador_tipo_fase 3 --para em-uso --por "Felipe" --curadoria "Laisa, 27/11"
    python -m treino.promover classificador_tipo_fase --rollback --por "Felipe" --motivo "regressão na demo"

Regras:
- `candidato → aprovado`: exige o portão (`verificar_portao`). A versão precisa da tag `avaliacao_run_id`. Para
  `lexai-motor`, essa execução é a do portão entre motores (`avaliacao/portao_motores.py`): tag `portao=aprovado` e
  `vencedor` igual à tag `motor` da versão. Para os outros modelos, as métricas da execução passam no portão de
  regressão contra `treino/portoes/linha_base.json`.
- `aprovado → em-uso`: exige a versão já `aprovado` **e** o registro da aprovação da Curadoria (`--curadoria`).
  A versão que estava em uso ganha o alias `anterior` (para o rollback) e a tag `estagio=historico`.
- `--rollback`: devolve o alias `em-uso` para a versão `anterior`. Sem `anterior`, remove o `em-uso`: o worker volta
  ao fixado em `worker/modelos/em_uso.yml` (o botão de emergência sempre funciona). Nos dois casos, a entrada do
  fixado volta a ser a de antes da promoção (tag `fixado_anterior`). `--se-em-uso V`: só desfaz se o em-uso for V.

Toda mudança vira uma linha em `docs/changelog_modelos.md` (manual: changelog para toda versão promovida). Ao entrar
`em-uso`, a CLI reescreve a entrada do modelo em `worker/modelos/em_uso.yml` (fixado para quando o MLflow não está no
ar; os comentários ficam) e, se o modelo já está em `treino/portoes/linha_base.json`, as métricas de referência dele.
Os dois arquivos vão no mesmo PR.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from treino.comum import RAIZ
from treino.portao_regressao import LINHA_BASE, comparar

CHANGELOG = RAIZ / "docs" / "changelog_modelos.md"
ESTAGIOS = ("candidato", "aprovado", "em-uso")
MODELO_MOTOR = "lexai-motor"
ARQUIVO_FIXADOS = RAIZ / "worker" / "modelos" / "em_uso.yml"
CAMPOS_FIXADOS = ("tipo", "motor", "versao", "repo", "revisao")  # as tags que viram o fixado; o resto é do registro


class PromocaoInvalida(RuntimeError):
    pass


def _alias(cliente, nome: str, alias: str):
    try:
        return cliente.get_model_version_by_alias(nome, alias)
    except Exception:  # noqa: BLE001 - alias inexistente
        return None


def registrar_changelog(linha: str, caminho=CHANGELOG) -> None:
    if not caminho.exists():
        caminho.write_text("# Changelog de modelos\n\nUma linha por promoção ou rollback (`treino/promover.py`).\n\n"
                           "| Quando | Modelo | Versão | Mudança | Por | Curadoria | Motivo |\n"
                           "|---|---|---|---|---|---|---|\n", encoding="utf-8")
    with caminho.open("a", encoding="utf-8") as f:
        f.write(linha + "\n")


def _run(cliente, run_id: str):
    try:
        return cliente.get_run(run_id)
    except Exception:  # noqa: BLE001 - execução apagada ou de outro servidor
        return None


def verificar_portao(cliente, nome: str, versao: str, linha_base: dict | None = None) -> list[str]:
    """Motivos que impedem `aprovado` (vazio = passou)."""
    tags = dict(cliente.get_model_version(nome, versao).tags or {})
    run_id = tags.get("avaliacao_run_id")
    if not run_id:
        return ["sem execução de avaliação ligada (tag avaliacao_run_id)"]
    run = _run(cliente, run_id)
    if run is None:
        return [f"execução de avaliação {run_id} não encontrada"]
    if nome == MODELO_MOTOR:
        falhas = []
        if run.data.tags.get("portao") != "aprovado":
            falhas.append(f"portao={run.data.tags.get('portao', '—')} na execução {run_id} (precisa de portao=aprovado)")
        if run.data.tags.get("vencedor") != tags.get("motor"):
            falhas.append(f"vencedor do portão é {run.data.tags.get('vencedor', '—')}, a versão é {tags.get('motor', '—')}")
        return falhas
    if linha_base is None:
        linha_base = json.loads(LINHA_BASE.read_text(encoding="utf-8"))
    if nome not in linha_base["modelos"]:
        return [f"{nome}: sem referência em linha_base.json"]
    return comparar(nome, linha_base["modelos"][nome], dict(run.data.metrics))


def _bloco_yaml(nome: str, entrada: dict[str, Any], antes: dict[str, Any], linhas_antes: list[str]) -> str:
    """No estilo do em_uso.yml: uma chave por linha, dicionário aninhado em uma linha, sem quebrar texto longo.
    A linha de uma chave cujo valor não mudou fica como estava (aspas, ordem, comentário no fim)."""
    import yaml

    def valor(v: Any) -> str:
        return yaml.safe_dump(v, default_flow_style=True, allow_unicode=True, sort_keys=False,
                              width=1 << 30).strip().removesuffix("...").strip()

    originais = {m.group(1): x for x in linhas_antes if (m := re.match(r"  ([\w-]+):", x))}
    corpo = "".join(originais[k] if k in originais and antes.get(k) == v else f"  {k}: {valor(v)}\n"
                    for k, v in entrada.items())
    return f"{nome}:\n{corpo}"


def _ler_entrada(nome: str, caminho: Path) -> dict | None:
    import yaml

    if not caminho.exists():
        return None
    entrada = (yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}).get(nome)
    return dict(entrada) if entrada is not None else None


def _escrever_entrada(nome: str, entrada: dict | None, caminho: Path) -> None:
    """Substitui o bloco `nome` (ou o remove, com `entrada=None`); o resto do arquivo fica como está."""
    texto = caminho.read_text(encoding="utf-8") if caminho.exists() else ""
    antes = _ler_entrada(nome, caminho) or {}
    linhas = texto.splitlines(keepends=True)
    inicio = next((i for i, x in enumerate(linhas) if re.match(rf"{re.escape(nome)}:\s*$", x)), None)
    if inicio is None:
        if entrada is None:
            return
        novo = texto + ("" if not texto or texto.endswith("\n") else "\n") + _bloco_yaml(nome, entrada, {}, [])
    else:
        fim = inicio + 1
        while fim < len(linhas) and linhas[fim][:1] in (" ", "\t"):  # o bloco: linhas indentadas sob a chave
            fim += 1
        bloco = "" if entrada is None else _bloco_yaml(nome, entrada, antes, linhas[inicio + 1:fim])
        novo = "".join(linhas[:inicio]) + bloco + "".join(linhas[fim:])
    caminho.write_text(novo, encoding="utf-8")


def atualizar_fixados(nome: str, tags: dict[str, Any], caminho: Path = ARQUIVO_FIXADOS) -> None:
    """Reescreve só a entrada `nome` do em_uso.yml (os comentários e as outras entradas ficam como estão)."""
    entrada = dict(_ler_entrada(nome, caminho) or {})
    entrada.update({k: str(tags[k]) for k in CAMPOS_FIXADOS if tags.get(k)})
    if tags.get("limiares"):
        entrada["limiares"] = {**(entrada.get("limiares") or {}), **json.loads(tags["limiares"])}
    _escrever_entrada(nome, entrada, caminho)


def atualizar_linha_base(nome: str, metricas: dict[str, float], caminho: Path = LINHA_BASE) -> bool:
    """Novas referências do portão de regressão, só para modelos que já estão em linha_base.json."""
    d = json.loads(caminho.read_text(encoding="utf-8"))
    ref = d["modelos"].get(nome)
    if ref is None:
        return False
    for metrica, regra in ref.get("metricas", {}).items():
        if metricas.get(metrica) is not None:
            regra["valor"] = round(float(metricas[metrica]), 4)
    caminho.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


def promover(cliente, nome: str, versao: str, para: str, por: str, curadoria: str | None = None,
             motivo: str = "", changelog=CHANGELOG, linha_base: dict | None = None, fixados: Path | None = None,
             arquivo_linha_base: Path | None = None) -> str:
    """`fixados`/`arquivo_linha_base`: arquivos a atualizar ao entrar em-uso (a CLI passa os do repositório)."""
    if para not in ESTAGIOS:
        raise PromocaoInvalida(f"estágio desconhecido: {para}")
    mv = cliente.get_model_version(nome, versao)
    estagio = (mv.tags or {}).get("estagio", "candidato")
    if para == "aprovado" and (falhas := verificar_portao(cliente, nome, versao, linha_base)):
        raise PromocaoInvalida(f"{nome} v{versao} não passa no portão: " + "; ".join(falhas))
    if para == "em-uso":
        if estagio != "aprovado":
            raise PromocaoInvalida(f"{nome} v{versao} está em '{estagio}': só versão 'aprovado' vai para em-uso")
        if not curadoria:
            raise PromocaoInvalida("em-uso exige o registro da aprovação da Curadoria (--curadoria)")
        atual = _alias(cliente, nome, "em-uso")
        if atual is not None and str(atual.version) != str(versao):
            cliente.set_registered_model_alias(nome, "anterior", atual.version)
            cliente.set_model_version_tag(nome, atual.version, "estagio", "historico")
        cliente.set_model_version_tag(nome, versao, "aprovado_por_curadoria", curadoria)
    cliente.set_registered_model_alias(nome, para, versao)
    cliente.set_model_version_tag(nome, versao, "estagio", para)
    if para == "em-uso":
        tags = {"versao": str(versao), **dict(mv.tags or {})}
        if fixados is not None:
            # o rollback restaura esta entrada: sem ela, "voltar ao fixado" voltaria ao motor que falhou
            cliente.set_model_version_tag(nome, versao, "fixado_anterior", json.dumps(_ler_entrada(nome, fixados)))
            atualizar_fixados(nome, tags, fixados)
        if arquivo_linha_base is not None and tags.get("avaliacao_run_id"):
            run = _run(cliente, tags["avaliacao_run_id"])
            if run is not None:
                atualizar_linha_base(nome, dict(run.data.metrics), arquivo_linha_base)
    quando = datetime.now().strftime("%Y-%m-%d %H:%M")
    registrar_changelog(f"| {quando} | {nome} | v{versao} | {estagio} → {para} | {por} | {curadoria or '—'} | {motivo or '—'} |",
                        changelog)
    return f"{nome} v{versao}: {estagio} → {para}"


def _restaurar_fixado(cliente, nome: str, versao_revertida, fixados: Path | None) -> None:
    if fixados is None or versao_revertida is None:
        return
    tag = dict(versao_revertida.tags or {}).get("fixado_anterior")
    if tag is not None:
        _escrever_entrada(nome, json.loads(tag), fixados)


def rollback(cliente, nome: str, por: str, motivo: str, changelog=CHANGELOG, fixados: Path | None = None,
             se_em_uso: str | None = None) -> str:
    """Devolve o em-uso à versão anterior (ou, sem anterior, ao fixado) e restaura o fixado de antes da promoção.

    `se_em_uso`: só desfaz se o em-uso for essa versão (o DAG passa a versão que ele mesmo promoveu: uma falha antes
    da promoção não pode reverter o motor saudável que já estava em uso)."""
    anterior = _alias(cliente, nome, "anterior")
    atual = _alias(cliente, nome, "em-uso")
    if se_em_uso is not None and (atual is None or str(atual.version) != str(se_em_uso)):
        em_uso = f"v{atual.version}" if atual is not None else "nenhum"
        return f"{nome}: nada a desfazer (em-uso é {em_uso}, não v{se_em_uso})"
    quando = datetime.now().strftime("%Y-%m-%d %H:%M")
    if anterior is None:
        if atual is None:
            raise PromocaoInvalida(f"{nome} não tem versão 'em-uso' nem 'anterior': nada a desfazer")
        cliente.delete_registered_model_alias(nome, "em-uso")
        cliente.set_model_version_tag(nome, atual.version, "estagio", "historico")
        _restaurar_fixado(cliente, nome, atual, fixados)
        registrar_changelog(f"| {quando} | {nome} | v{atual.version} | rollback (v{atual.version} → fixado) | {por} | — | "
                            f"{motivo} |", changelog)
        return f"{nome}: em-uso removido (v{atual.version}); o worker volta ao fixado em worker/modelos/em_uso.yml"
    cliente.set_registered_model_alias(nome, "em-uso", anterior.version)
    cliente.set_model_version_tag(nome, anterior.version, "estagio", "em-uso")
    if atual is not None:
        cliente.set_model_version_tag(nome, atual.version, "estagio", "historico")
        cliente.delete_registered_model_alias(nome, "anterior")
        _restaurar_fixado(cliente, nome, atual, fixados)
    de = f"v{atual.version}" if atual is not None else "—"
    registrar_changelog(f"| {quando} | {nome} | v{anterior.version} | rollback ({de} → v{anterior.version}) | {por} | — | "
                        f"{motivo} |", changelog)
    return f"{nome}: em-uso volta para v{anterior.version}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("modelo")
    ap.add_argument("versao", nargs="?")
    ap.add_argument("--para", choices=ESTAGIOS)
    ap.add_argument("--rollback", action="store_true")
    ap.add_argument("--por", required=True)
    ap.add_argument("--curadoria")
    ap.add_argument("--motivo", default="")
    ap.add_argument("--se-em-uso", help="rollback só se o em-uso for esta versão (o DAG passa a que promoveu)")
    a = ap.parse_args()
    from mlflow import MlflowClient

    from treino.comum import iniciar_mlflow

    iniciar_mlflow("promocoes")
    cliente = MlflowClient()
    if a.rollback:
        print(rollback(cliente, a.modelo, a.por, a.motivo or "rollback", fixados=ARQUIVO_FIXADOS, se_em_uso=a.se_em_uso))
    else:
        if not (a.versao and a.para):
            ap.error("informe a versão e --para, ou use --rollback")
        print(promover(cliente, a.modelo, a.versao, a.para, a.por, a.curadoria, a.motivo,
                       fixados=ARQUIVO_FIXADOS, arquivo_linha_base=LINHA_BASE))


if __name__ == "__main__":
    main()
