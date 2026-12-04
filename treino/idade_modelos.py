"""Idade dos modelos em uso (ML Test Score, Mo4: "os modelos não estão velhos demais").

Lei e jurisprudência mudam devagar e sem aviso: um modelo que não é trocado nem revalidado há meses envelhece sem que
nenhuma métrica caia de repente. A data de cada modelo em uso vem do MLflow (`creation_timestamp` da versão com o
alias em-uso) ou, no fixado, do sufixo `@AAAA-MM-DD` da versão. Sem data (ex.: repositório do HF por revisão), não
há alerta, mas o modelo vai para `sem_data`, para não sumir em silêncio.

    uv run python -m treino.idade_modelos [--limite-dias 90] [--saida dados/output/monitoramento/idade.json]

Sai com 2 se houver alerta (o mesmo padrão da deriva: o DAG aceita 0 e 2).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from treino.comum import RAIZ
from worker.modelos.registro import ModeloEmUso

SAIDA = RAIZ / "dados" / "output" / "monitoramento" / "idade.json"
LIMITE_DIAS = 90
_DATA = re.compile(r"@(\d{4}-\d{2}-\d{2})$")


def _data(m: ModeloEmUso, datas_mlflow: dict[str, date]) -> date | None:
    if m.origem == "mlflow" and m.nome in datas_mlflow:
        return datas_mlflow[m.nome]
    if achado := _DATA.search(m.versao):
        return date.fromisoformat(achado.group(1))
    return None


def relatorio(modelos: dict[str, ModeloEmUso], hoje: date, limite_dias: int = LIMITE_DIAS,
              datas_mlflow: dict[str, date] | None = None) -> dict:
    idades, sem_data, alertas = {}, [], []
    for nome, m in sorted(modelos.items()):
        quando = _data(m, datas_mlflow or {})
        if quando is None:
            sem_data.append(nome)
            continue
        idades[nome] = (hoje - quando).days
        if idades[nome] > limite_dias:
            alertas.append(f"{nome} ({m.versao}) em uso há {idades[nome]} dias (limite {limite_dias}): revalidar")
    return dict(hoje=hoje.isoformat(), limite_dias=limite_dias, idades=idades, sem_data=sem_data, alertas=alertas)


def idade(modelos: dict[str, ModeloEmUso], hoje: date, limite_dias: int = LIMITE_DIAS,
          datas_mlflow: dict[str, date] | None = None) -> list[str]:
    """Os alertas: modelos em uso há mais de `limite_dias`."""
    return relatorio(modelos, hoje, limite_dias, datas_mlflow)["alertas"]


def _modelos_e_datas() -> tuple[dict[str, ModeloEmUso], dict[str, date]]:
    """Os modelos em uso agora, com o motor de resposta, e as datas das versões do MLflow."""
    import os

    from worker.modelos.registro import ALIAS_EM_USO, _cliente_mlflow, carregar_em_uso
    from worker.motores import MODELO_MOTOR, resolver_motor

    cliente = _cliente_mlflow(os.getenv("MLFLOW_TRACKING_URI"))
    modelos = carregar_em_uso(cliente=cliente) if cliente is not None else carregar_em_uso(tracking_uri="")
    motor = resolver_motor(cliente=cliente) if cliente is not None else resolver_motor(cliente=None, fixados=None,
                                                                                      env={})
    if motor.origem == "fixado":
        from worker.modelos.registro import FIXADOS

        versao = str((FIXADOS.get(MODELO_MOTOR) or {}).get("versao", motor.versao))
    else:
        versao = motor.versao
    modelos[MODELO_MOTOR] = ModeloEmUso(nome=MODELO_MOTOR, tipo="motor", versao=versao, origem=motor.origem)
    datas: dict[str, date] = {}
    for nome, m in modelos.items():
        if m.origem == "mlflow" and cliente is not None:
            try:
                mv = cliente.get_model_version_by_alias(nome, ALIAS_EM_USO)
                datas[nome] = datetime.fromtimestamp(mv.creation_timestamp / 1000, UTC).date()
            except Exception:  # noqa: BLE001 - sem data: o modelo vai para sem_data
                pass
    return modelos, datas


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limite-dias", type=int, default=LIMITE_DIAS)
    ap.add_argument("--saida", type=Path, default=SAIDA)
    ap.add_argument("--hoje", type=date.fromisoformat, default=None, help="AAAA-MM-DD (testes); padrão: hoje")
    a = ap.parse_args(argv)
    modelos, datas = _modelos_e_datas()
    r = relatorio(modelos, a.hoje or date.today(), a.limite_dias, datas)
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    a.saida.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    for alerta in r["alertas"]:
        print("ALERTA", alerta)
    print(f"{len(r['idades'])} modelos com data, {len(r['sem_data'])} sem data, {len(r['alertas'])} alertas")
    if r["alertas"]:
        sys.exit(2)


if __name__ == "__main__":
    main()
