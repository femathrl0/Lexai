"""Benchmarks antigos viram execuções clicáveis no MLflow (F3): a história do projeto na mesma tela das avaliações novas.

Um adaptador por tipo de arquivo (`FONTES`, padrão glob relativo à raiz → função). Cada execução vai para um experimento
`lexai-historico-*`, com início na **data original** (do nome do arquivo, do campo `gerado_em` ou do último commit) e as
tags `backfill=true`, `origem`, `origem_sha256`, `data_original`. Idempotente: a tag `backfill_id`
(sha256 de origem_sha256 + experimento + nome) identifica a execução; se já existe, é pulada.

    uv run python -m avaliacao.backfill_mlflow       # MLflow do Compose, ou o SQLite local (mlflow.db)

Só números finitos viram métrica; texto sem número (ex.: "modelos, prompt e índice") não vira execução.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]


@dataclass
class ExecucaoAntiga:
    experimento: str
    nome: str
    data: str  # AAAA-MM-DD
    parametros: dict
    metricas: dict[str, float]
    origem: Path


def numero(valor: Any) -> dict[str, float]:
    """0.5 → {valor}; "9/11" → {valor: 9/11, numerador, denominador}; "0.912 / 0.9" → {valor, valor_2}; texto → {}."""
    if isinstance(valor, bool):
        return {}
    if isinstance(valor, int | float):
        return {"valor": float(valor)} if math.isfinite(valor) else {}
    s = str(valor).strip()
    if m := re.fullmatch(r"(\d+)/(\d+)", s):
        a, b = float(m.group(1)), float(m.group(2))
        return {"valor": a / b, "numerador": a, "denominador": b} if b else {}
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", s)]
    if not nums or re.search(r"[A-Za-zÀ-ú]", s):
        return {}
    return {"valor": nums[0], **{f"valor_{i}": n for i, n in enumerate(nums[1:], start=2)}}


def _num(d: dict) -> dict[str, float]:
    """Só os números finitos de um dicionário raso (bool fica de fora: não é medida)."""
    return {k: float(v) for k, v in d.items()
            if isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v)}


def _data(caminho: Path, d: Any = None) -> str:
    if m := re.match(r"(\d{4}-\d{2}-\d{2})_", caminho.name):
        return m.group(1)
    if isinstance(d, dict) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d.get("gerado_em", ""))):
        return str(d["gerado_em"])
    try:
        data = subprocess.run(["git", "log", "-1", "--format=%cs", "--", str(caminho)], cwd=RAIZ,
                              capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        data = ""
    return data or datetime.fromtimestamp(caminho.stat().st_mtime, UTC).strftime("%Y-%m-%d")


def _ler(caminho: Path) -> Any:
    return json.loads(caminho.read_text(encoding="utf-8"))


def _nome_seguro(s: str) -> str:
    return re.sub(r"[^\w.\- /:]", "_", s)[:250]


# --- adaptadores ---

def metricas_finais(caminho: Path) -> list[ExecucaoAntiga]:
    d = _ler(caminho)
    data = _data(caminho, d)
    return [ExecucaoAntiga("lexai-historico-metricas-finais", f"{x['grupo']} · {x['metrica']}", data,
                           dict(grupo=x["grupo"], metrica=x["metrica"], origem_medida=x.get("origem", ""),
                                nota=x.get("nota", "")), m, caminho)
            for x in d["linhas"] if (m := numero(x.get("valor")))]


def recuperacao_jurisprudencia(caminho: Path) -> list[ExecucaoAntiga]:
    d = _ler(caminho)
    return [ExecucaoAntiga("lexai-historico-recuperacao-jurisprudencia", config, _data(caminho, d),
                           dict(configuracao=config), _num(v["metricas"]), caminho)
            for config, v in d.items() if isinstance(v, dict) and _num(v.get("metricas") or {})]


def configuracoes(caminho: Path) -> list[ExecucaoAntiga]:
    d = _ler(caminho)
    modelo = re.sub(r"^\d{4}-\d{2}-\d{2}_", "", caminho.stem)
    execucoes = []
    for config, v in d.items():
        r = _num(v.get("resumo") or {}) if isinstance(v, dict) else {}
        if not r:
            continue
        if r.get("n"):
            r["taxa_recusa_correta"] = r.get("recusa_correta", 0) / r["n"]
        if r.get("fonte_n"):
            r["taxa_fonte_esperada"] = r.get("fonte_ok", 0) / r["fonte_n"]
        execucoes.append(ExecucaoAntiga("lexai-historico-configuracoes", f"{_data(caminho)} · {modelo} · {config}",
                                        _data(caminho),
                                        dict(configuracao=config, modelo=modelo), r, caminho))
    return execucoes


def geracao_kernel(caminho: Path) -> list[ExecucaoAntiga]:
    d = _ler(caminho)
    return [ExecucaoAntiga("lexai-historico-geracao-kernel", caminho.stem, _data(caminho, d),
                           dict(gpu=str(d.get("gpu", "")), ollama=str((d.get("ollama") or {}).get("version", ""))),
                           _num(d), caminho)]


def _resumo_perguntas(linhas: list[dict]) -> dict[str, float]:
    def media(chave):
        vals = [float(x[chave]) for x in linhas if isinstance(x.get(chave), int | float) and not isinstance(x.get(chave), bool)]
        return mean(vals) if vals else None

    def taxa(chave):
        vals = [bool(x[chave]) for x in linhas if x.get(chave) is not None]
        return sum(vals) / len(vals) if vals else None

    geradas = sum(int(x.get("frases_geradas") or 0) for x in linhas)
    liberadas = sum(int(x.get("frases_liberadas") or 0) for x in linhas)
    tempos = [sum(v for v in (x.get("tempos") or {}).values() if isinstance(v, int | float)) for x in linhas]
    m = dict(n=len(linhas), taxa_acao_ok=taxa("acao_ok"), taxa_fonte_ok=taxa("fonte_ok"), frases_geradas=geradas,
             frases_liberadas=liberadas, taxa_liberacao=liberadas / geradas if geradas else None,
             aprovacao_1a_validacao=media("aprovacao_1a_validacao"), legibilidade=media("legibilidade"),
             devolucoes=sum(len(x.get("devolucoes") or []) for x in linhas),
             segundos_media=mean(tempos) if tempos else None,
             dado_pessoal_vazou=sum(bool(x.get("dado_pessoal_vazou")) for x in linhas))
    return _num(m)


def resultados_agentes(caminho: Path) -> list[ExecucaoAntiga]:
    d = _ler(caminho)
    data, nome = _data(caminho), re.sub(r"^\d{4}-\d{2}-\d{2}_", "", caminho.stem)
    if isinstance(d, dict) and "escolhido" in d:  # calibração do NLI
        m = {f"escolhido.{k}": v for k, v in _num(d["escolhido"]).items()}
        m |= {f"limiar_0_5.{k}": v for k, v in _num(d.get("limiar_anterior_0_5") or {}).items()}
        m["n"] = float(d["n"])
        return [ExecucaoAntiga("lexai-historico-calibracao-nli", f"{data} · {nome}", data,
                               dict(modelo=d.get("modelo", ""), regra=d.get("regra", ""),
                                    atingiu_portao=d.get("atingiu_portao")), m, caminho)]
    if isinstance(d, list) and d and "achados" in d[0]:  # recuperação dos agentes
        ok = [bool(x.get("ok")) for x in d]
        return [ExecucaoAntiga("lexai-historico-recuperacao-agentes", f"{data} · {nome}", data, dict(variante=nome),
                               dict(n=float(len(d)), taxa_ok=sum(ok) / len(ok)), caminho)]
    if isinstance(d, list) and d and "acao_ok" in d[0]:  # bateria de perguntas dos agentes
        return [ExecucaoAntiga("lexai-historico-agentes", f"{data} · {nome}", data, dict(variante=nome),
                               _resumo_perguntas(d), caminho)]
    return []


FONTES: dict[str, Callable[[Path], list[ExecucaoAntiga]]] = {
    "avaliacao/resultados/metricas_finais_ia.json": metricas_finais,
    "avaliacao/resultados/recuperacao_jurisprudencia.json": recuperacao_jurisprudencia,
    "avaliacao/configuracoes/resultados/*.json": configuracoes,
    "dados/relatorios/integracao/geracao/resumo_kernel*.json": geracao_kernel,
    "avaliacao/agentes/resultados/*.json": resultados_agentes,
}


def coletar() -> list[ExecucaoAntiga]:
    return [e for padrao, adaptador in FONTES.items() for arq in sorted(RAIZ.glob(padrao)) for e in adaptador(arq)]


# --- envio ---

def _sha256(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def enviar(execucoes: list[ExecucaoAntiga], mlflow) -> int:
    """Cria as execuções que ainda não existem. Devolve quantas criou."""
    from mlflow.entities import Metric, Param

    cliente = mlflow.MlflowClient()
    criadas = 0
    for e in execucoes:
        exp = cliente.get_experiment_by_name(e.experimento)
        exp_id = exp.experiment_id if exp else cliente.create_experiment(e.experimento)
        sha = _sha256(e.origem)
        chave = hashlib.sha256(f"{sha}\n{e.experimento}\n{e.nome}".encode()).hexdigest()
        if cliente.search_runs([exp_id], filter_string=f"tags.backfill_id = '{chave}'", max_results=1):
            continue
        inicio = int(datetime.strptime(e.data, "%Y-%m-%d").replace(tzinfo=UTC).timestamp() * 1000)
        try:
            origem = str(e.origem.resolve().relative_to(RAIZ))
        except ValueError:
            origem = str(e.origem)
        tags = dict(backfill="true", backfill_id=chave, origem=origem, origem_sha256=sha, data_original=e.data)
        run = cliente.create_run(exp_id, start_time=inicio, tags=tags, run_name=e.nome[:250])
        cliente.log_batch(run.info.run_id,
                          metrics=[Metric(_nome_seguro(k), v, inicio, 0) for k, v in e.metricas.items()],
                          params=[Param(_nome_seguro(k), str(v)[:500]) for k, v in e.parametros.items()])
        cliente.set_terminated(run.info.run_id, end_time=inicio)
        criadas += 1
    return criadas


def main() -> None:
    from treino.comum import iniciar_mlflow

    mlflow = iniciar_mlflow("lexai-historico-metricas-finais")
    execucoes = coletar()
    print(f"{enviar(execucoes, mlflow)} execuções criadas de {len(execucoes)} ({mlflow.get_tracking_uri()})")


if __name__ == "__main__":
    main()
