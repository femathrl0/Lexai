"""Portão entre motores (F3): qual motor atende, decidido por regra a partir das avaliações registradas no MLflow.

1. **Veto** (absoluto): erro grave na regressão de fidelidade, armadilha respondida em vez de recusada, caso que falhou,
   ou métrica obrigatória ausente. Um motor não ganha por omissão.
2. **Ordem** entre os aprovados: maior taxa de fonte esperada, depois maior fidelidade NLI; a latência p50 só desempata.
   Segurança jurídica antes de qualidade, qualidade antes de velocidade.
3. **Desvio**: nenhum aprovado → fica o motor atual, e a decisão diz isso.

O juiz LLM nunca entra aqui (desenho, seção do portão). A decisão humana vem depois, no Airflow (Tarefa 22).

    uv run python -m avaliacao.portao_motores --resultado agentes=regressao.json --resultado agentes=demo.json \\
        --resultado v36=regressao.json --resultado v36=demo.json [--atual agentes] --saida decisao.json

Cada `resultado.json` é o do avaliador (`{"conjunto", "agregado", "run_id"}`); as métricas viram `<conjunto>.<nome>`.
Sai com 0 também no desvio: é uma decisão, não um erro. A última linha impressa é o run_id do portão.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

EXPERIMENTO = "lexai-avaliacao-motor"
VETOS = ("regressao.erros_graves", "demo.recusas_erradas_armadilha", "regressao.n_falhas", "demo.n_falhas")
ORDEM = ("demo.taxa_fonte_esperada", "demo.fidelidade_nli", "demo.latencia_p50")
OBRIGATORIAS = VETOS + ORDEM


@dataclass(frozen=True)
class Decisao:
    vencedor: str
    motivo: str
    vetos: dict[str, list[str]]
    desvio: bool
    ranking: list[str]


def _vetos(m: dict[str, Any]) -> list[str]:
    ausentes = [f"{k} ausente" for k in OBRIGATORIAS if m.get(k) is None]
    return ausentes + [f"{k}={m[k]}" for k in VETOS if m.get(k) is not None and m[k] > 0]


def _chave(m: dict[str, Any]) -> tuple[float, float, float]:
    return (-float(m["demo.taxa_fonte_esperada"]), -float(m["demo.fidelidade_nli"]), float(m["demo.latencia_p50"]))


def _motivo(ranking: list[str], resultados: dict[str, dict]) -> str:
    primeiro = resultados[ranking[0]]
    if len(ranking) == 1:
        return f"{ranking[0]} é o único sem veto"
    segundo = resultados[ranking[1]]
    for k, nome in (("demo.taxa_fonte_esperada", "fonte esperada"), ("demo.fidelidade_nli", "fidelidade NLI")):
        if primeiro[k] != segundo[k]:
            return f"{ranking[0]} vence por {nome} ({primeiro[k]:.3f} contra {segundo[k]:.3f})"
    return (f"{ranking[0]} vence no desempate por latência p50 ({primeiro['demo.latencia_p50']:.1f}s contra "
            f"{segundo['demo.latencia_p50']:.1f}s): fonte e NLI empatados")


def decidir(resultados: dict[str, dict], atual: str = "agentes") -> Decisao:
    vetos = {motor: v for motor, m in resultados.items() if (v := _vetos(m))}
    aprovados = [motor for motor in resultados if motor not in vetos]
    if not aprovados:
        return Decisao(atual, f"nenhum motor passou nos vetos: fica o atual ({atual})", vetos, True, [])
    # sorted é estável: empate total mantém a ordem de entrada
    ranking = sorted(aprovados, key=lambda motor: _chave(resultados[motor]))
    return Decisao(ranking[0], _motivo(ranking, resultados), vetos, False, ranking)


def juntar(caminhos: list[Path]) -> tuple[dict[str, Any], dict[str, str]]:
    """As avaliações de um motor (uma por conjunto) numa só tabela `<conjunto>.<métrica>`, e os run_id por conjunto."""
    metricas: dict[str, Any] = {}
    runs: dict[str, str] = {}
    for caminho in caminhos:
        r = json.loads(Path(caminho).read_text(encoding="utf-8"))
        metricas.update({f"{r['conjunto']}.{k}": v for k, v in r["agregado"].items()})
        runs[r["conjunto"]] = r.get("run_id") or "-"
    return metricas, runs


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--resultado", action="append", required=True, metavar="MOTOR=CAMINHO")
    ap.add_argument("--atual", default="agentes")
    ap.add_argument("--saida", type=Path, default=Path("decisao.json"))
    a = ap.parse_args(argv)
    por_motor: dict[str, list[Path]] = {}
    for item in a.resultado:
        motor, _, caminho = item.partition("=")
        por_motor.setdefault(motor, []).append(Path(caminho))
    resultados, runs = {}, {}
    for motor, caminhos in por_motor.items():
        resultados[motor], runs[motor] = juntar(caminhos)
    d = decidir(resultados, atual=a.atual)

    from treino.comum import registrar_execucao, tags_padrao

    tags = tags_padrao(avaliacao="portao", portao="desvio" if d.desvio else "aprovado", vencedor=d.vencedor,
                       **{f"avaliacao.{m}.{c}": r for m, rs in runs.items() for c, r in rs.items()})
    saida = dict(asdict(d), atual=a.atual, resultados=resultados)
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    a.saida.write_text(json.dumps(saida, ensure_ascii=False, indent=2), encoding="utf-8")
    metricas = {f"{m}.{k}": v for m, ms in resultados.items() for k, v in ms.items()}
    run_id = registrar_execucao(experimento=EXPERIMENTO, nome=f"portao-{datetime.now():%Y%m%d-%H%M}",
                                parametros=dict(atual=a.atual, motores=",".join(sorted(resultados))),
                                metricas=metricas, tags=tags, artefatos=[a.saida])
    a.saida.write_text(json.dumps({**saida, "run_id": run_id}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(d.motivo)
    print(run_id)


if __name__ == "__main__":
    main()
