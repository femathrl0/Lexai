"""Manutenção diária.

- `limpar_armazenamento` (RNF01): apaga entradas de upload esquecidas e originais com o prazo de guarda vencido
  (`PRAZO_GUARDA_DIAS`). Ver worker/manutencao.py.
- `checar_prompts`: compara o hash da pasta `prompts/` com a Variable `lexai_prompts_sha256`; se mudou, atualiza a
  Variable e emite o Asset `lexai://prompts`, que dispara a reavaliação dos motores (`lexai_motor`). Sem mudança, a
  tarefa é pulada e nada é emitido. Na primeira vez (sem Variable), só grava o hash.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from airflow.exceptions import AirflowSkipException
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, Asset, Variable, task

from orquestracao.etapas import ASSET_PROMPTS, LIMPAR_ARMAZENAMENTO

with DAG(
    dag_id="lexai_manutencao",
    description="limpeza da entrada e do prazo de guarda no S3; prompts mudados disparam a reavaliação dos motores",
    schedule="30 6 * * *",
    start_date=datetime(2026, 11, 23),
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["lexai", "privacidade"],
) as dag:
    BashOperator(task_id="limpar_armazenamento", bash_command=LIMPAR_ARMAZENAMENTO)

    @task(task_id="checar_prompts", outlets=[Asset(ASSET_PROMPTS)])
    def checar_prompts() -> str:
        from orquestracao.decisoes import prompts_sha256

        atual, anterior = prompts_sha256(), Variable.get("lexai_prompts_sha256", default=None)
        if atual == anterior:
            raise AirflowSkipException("prompts sem mudança")
        Variable.set("lexai_prompts_sha256", atual)
        if anterior is None:
            raise AirflowSkipException("primeiro hash dos prompts gravado; nada a reavaliar")
        print(f"prompts mudaram: {anterior[:12]} → {atual[:12]}")
        return atual

    checar_prompts()
