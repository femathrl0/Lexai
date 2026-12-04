"""Meta-avaliação (F3): quanto cada avaliador concorda com o especialista, antes de deixá-lo decidir alguma coisa.

- **Regras** (validador v3) e **juiz LLM 27B** contra o advogado revisor, nas 25 respostas que ele reprovou
  (`dados/relatorios/integracao/juiz/concordancia_humano_27b.csv`). O juiz aprovou todas: concordância 0/25, e por isso
  ele não entra em nenhum portão (desenho, seção do portão).
- **NLI** nos 105 pares-ouro, no limiar em uso, lido da calibração que a Validação cita
  (`worker/evidencia/agentes/validacao.py`, `LIMIAR_SUSTENTA`).

Limitação declarada no resultado: o gabarito só tem reprovações, então concordância = especificidade (reprovar o que
é ruim). A sensibilidade a respostas boas não é medida aqui.

    uv run python -m avaliacao.meta_avaliacao [--saida dados/relatorios/mlops/meta_avaliacao.json]

Grava o JSON e uma execução no experimento `lexai-meta-avaliacao`; a última linha impressa é o run_id.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
JUIZ = RAIZ / "dados" / "relatorios" / "integracao" / "juiz"
# A calibração em produção (citada em validacao.py): janelas por dispositivo, números e sobreposição lexical ≥ 0,2.
# Não é "o arquivo mais recente": as variantes de 24/11 foram medidas no mesmo dia e só a _20 foi adotada.
CALIBRACAO_NLI = RAIZ / "avaliacao" / "agentes" / "resultados" / "2026-11-24_calibracao_nli_E_janela_lexical_20.json"
SAIDA = RAIZ / "dados" / "relatorios" / "mlops" / "meta_avaliacao.json"
EXPERIMENTO = "lexai-meta-avaliacao"
AVALIADORES = {"regras": "veredito_regra", "juiz_27b": "veredito_modelo"}


def concordancia(caminho: Path = JUIZ / "concordancia_humano_27b.csv") -> dict[str, Any]:
    with caminho.open(encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    resultado: dict[str, Any] = {}
    reprovadas = [x for x in linhas if x["veredito_humano"] == "reprovada"]
    for nome, coluna in AVALIADORES.items():
        iguais = sum(x[coluna] == x["veredito_humano"] for x in linhas)
        pegas = sum(x[coluna] == "reprovada" for x in reprovadas)
        resultado[nome] = dict(n=len(linhas), concordancia=round(iguais / len(linhas), 4),
                               especificidade=round(pegas / len(reprovadas), 4) if reprovadas else None)
    if len(reprovadas) == len(linhas):
        resultado["limitacao"] = "gabarito só com reprovações"
    return resultado


def nli_pares_ouro(caminho: Path = CALIBRACAO_NLI) -> dict[str, Any]:
    from worker.evidencia.agentes.validacao import LIMIAR_SUSTENTA

    d = json.loads(caminho.read_text(encoding="utf-8"))
    linha = next(t for t in d["tabela"] if abs(t["limiar"] - LIMIAR_SUSTENTA) < 1e-9)
    return dict(arquivo=caminho.name, modelo=d["modelo"], n=d["n"], limiar=LIMIAR_SUSTENTA,
                precisao=linha["precisao"], recall=linha["recall"], f1=linha["f1"],
                liberadas_falsas=linha["liberadas_falsas"], barradas_boas=linha["barradas_boas"])


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--saida", type=Path, default=SAIDA)
    a = ap.parse_args(argv)
    c, n = concordancia(), nli_pares_ouro()
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    a.saida.write_text(json.dumps(dict(concordancia=c, nli=n), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    from treino.comum import registrar_execucao, tags_padrao

    metricas = {f"{av}.{k}": v for av in AVALIADORES for k, v in c[av].items()}
    metricas |= {f"nli.{k}": v for k, v in n.items() if k in ("precisao", "recall", "f1", "liberadas_falsas", "barradas_boas")}
    run_id = registrar_execucao(experimento=EXPERIMENTO, nome="meta-avaliacao",
                                parametros=dict(calibracao_nli=n["arquivo"], modelo_nli=n["modelo"], limiar=n["limiar"],
                                                limitacao=c.get("limitacao", "-")),
                                metricas=metricas, tags=tags_padrao(avaliacao="meta"), artefatos=[a.saida])
    print(f"regras {c['regras']['concordancia']:.2f} · juiz 27B {c['juiz_27b']['concordancia']:.2f} · "
          f"NLI p={n['precisao']} r={n['recall']} @ {n['limiar']}")
    print(run_id)


if __name__ == "__main__":
    main()
