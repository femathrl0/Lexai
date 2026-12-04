"""Atualização do corpus jurídico (manual): ingestão → regressão → aprovação da Curadoria → promoção → smoke test.

O corpus é tratado como modelo: a versão candidata só segue se não perdeu recall da fonte esperada (regressão), e só
vira `em_uso` com a aprovação de uma pessoa na tela do Airflow (`ApprovalOperator`; rejeitar pula o resto, sem falha).
A promoção emite o Asset `lexai://corpus_juridico/em_uso`, que dispara a reavaliação dos motores (`lexai_motor`).
O smoke test confere que a API responde com fonte depois da troca; o corpus não tem rollback automático (a versão
anterior vira histórico): se o smoke reprovar, a falha fica em falhas.jsonl e o reverso é manual (manual do corpus).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.hitl import ApprovalOperator
from airflow.sdk import DAG, Asset, get_current_context, task

from orquestracao.avisos import ao_falhar
from orquestracao.etapas import (
    ASSET_CORPUS,
    ENV_TAREFAS,
    INGERIR_CORPUS,
    PROMOVER_CORPUS,
    SMOKE,
    XCOM_VERSAO_CORPUS,
    pasta_jinja,
)

PASTA = pasta_jinja("lexai_corpus")

with DAG(
    dag_id="lexai_corpus",
    description="corpus jurídico: candidata, regressão, aprovação da Curadoria, promoção e smoke test",
    schedule=None,
    start_date=datetime(2026, 12, 4),
    catchup=False,
    max_active_runs=1,
    default_args={"on_failure_callback": ao_falhar},
    tags=["lexai", "corpus", "mlops"],
) as dag:
    ingerir = BashOperator(task_id="ingerir", bash_command=INGERIR_CORPUS(f"{PASTA}/ingestao.json"),
                           env=ENV_TAREFAS, append_env=True)

    @task.short_circuit(task_id="regressao_ok")
    def regressao_ok() -> bool:
        from orquestracao.decisoes import corpus_pode_seguir
        from orquestracao.etapas import pasta_execucao

        ctx = get_current_context()
        ingestao = json.loads((Path(pasta_execucao("lexai_corpus", ctx["run_id"])) / "ingestao.json").read_text())
        ok, motivo = corpus_pode_seguir(ingestao)
        ctx["ti"].xcom_push(key="versao", value=ingestao["versao"])
        ctx["ti"].xcom_push(key="resumo", value=motivo + f"\n\nPor tipo de fonte: {ingestao.get('por_tipo')}")
        print(motivo)
        return ok

    aprovacao = ApprovalOperator(
        task_id="aprovacao_curadoria",
        subject="Promover corpus " + XCOM_VERSAO_CORPUS + "?",
        body='{{ ti.xcom_pull(task_ids="regressao_ok", key="resumo") }}',
    )
    promover = BashOperator(task_id="promover", bash_command=PROMOVER_CORPUS(XCOM_VERSAO_CORPUS, "Curadoria (Airflow)"),
                            env=ENV_TAREFAS, append_env=True, outlets=[Asset(ASSET_CORPUS)])
    smoke = BashOperator(task_id="smoke", bash_command=SMOKE, env=ENV_TAREFAS, append_env=True)

    ingerir >> regressao_ok() >> aprovacao >> promover >> smoke
