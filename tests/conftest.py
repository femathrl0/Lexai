import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _previsoes_em_pasta_temporaria(tmp_path, monkeypatch):
    """O log de previsões (worker/modelos/monitoramento.py) nunca escreve em dados/ durante os testes."""
    monkeypatch.setenv("LEXAI_PREVISOES_DIR", str(tmp_path / "previsoes"))


@pytest.fixture(autouse=True)
def _sem_banco(monkeypatch):
    """Os testes nunca gravam em `resultados` de um Postgres de verdade (worker/publicacao.py)."""
    import worker.publicacao as publicacao

    monkeypatch.setenv("LEXAI_SEM_BANCO", "1")
    monkeypatch.setattr(publicacao, "_PADRAO", None)


@pytest.fixture
def mlflow_local(tmp_path, monkeypatch):
    """MLflow num SQLite temporário, sem servidor. Devolve o módulo `mlflow`."""
    mlflow = pytest.importorskip("mlflow")
    monkeypatch.chdir(tmp_path)  # o SQLite guarda artefatos em ./mlruns: nunca dentro do repositório
    uri = f"sqlite:///{tmp_path}/mlflow.db"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    monkeypatch.setenv("MLFLOW_REGISTRY_URI", uri)
    monkeypatch.setenv("MLFLOW_DISABLE_AGENT_HINT", "1")
    mlflow.set_tracking_uri(uri)
    mlflow.set_registry_uri(uri)
    _esquecer_experimento(mlflow)
    yield mlflow
    _esquecer_experimento(mlflow)
    mlflow.set_tracking_uri(None)
    mlflow.set_registry_uri(None)


def _esquecer_experimento(mlflow):
    """`set_experiment` guarda o id na memória do processo e em MLFLOW_EXPERIMENT_ID: num banco novo, esse id não
    existe (o teste seguinte falharia com 'No Experiment with id=1')."""
    import os

    mlflow.tracking.fluent._active_experiment_id = None
    os.environ.pop("MLFLOW_EXPERIMENT_ID", None)


@pytest.fixture(autouse=True)
def _sem_rastro_real(monkeypatch):
    """Os testes nunca mandam traces para um MLflow de verdade (worker/modelos/rastro.py); quem testa o rastro religa."""
    monkeypatch.setenv("LEXAI_RASTRO", "0")


@pytest.fixture
def motores_falsos():
    """Os dois motores com componentes falsos (sem LLM, banco nem modelos): avaliacao/dubles.py."""
    from avaliacao.dubles import motores_falsos as fabricar

    return fabricar()
