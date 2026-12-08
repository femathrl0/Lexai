"""Bancada: o que o resto do plano de MLOps supõe do MLflow, sem servidor (SQLite local).

Se um destes falhar, o registro (`lexai-motor` com aliases) ou o tracing das respostas não pode ser
testado no CI e só é conferido no M4.
"""

import pytest

pytestmark = pytest.mark.mlflow


def test_registro_e_alias_em_sqlite(mlflow_local):
    from mlflow import MlflowClient

    c = MlflowClient()
    c.create_registered_model("lexai-motor")
    with mlflow_local.start_run() as run:
        pass
    mv = c.create_model_version("lexai-motor", source=f"runs:/{run.info.run_id}/x", run_id=run.info.run_id)
    c.set_registered_model_alias("lexai-motor", "em-uso", mv.version)
    assert c.get_model_version_by_alias("lexai-motor", "em-uso").version == mv.version


def test_span_sem_contexto(mlflow_local):
    raiz = mlflow_local.start_span_no_context(name="resposta", attributes={"motor": "agentes"})
    filho = mlflow_local.start_span_no_context(name="triagem", parent_span=raiz)
    filho.end()
    raiz.end()
    # A exportação de traces no MLflow 3 é assíncrona: sem o flush, a busca ainda não vê o trace.
    mlflow_local.flush_trace_async_logging()
    assert len(mlflow_local.search_traces(return_type="list")) == 1
