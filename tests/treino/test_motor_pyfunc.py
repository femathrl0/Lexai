"""lexai-motor no registro: um pyfunc que carrega a configuração congelada do motor (quem serve é o worker)."""
import pytest

from treino.motor_pyfunc import ConfigMotor, registrar_motor

CONFIG_V36 = ConfigMotor(motor="v36", versao="v36@2026-12-08", llm_backend="ollama", llm_modelo="qwen3:8b",
                         prompts={"redacao": "ab12cd34ef56"}, corpus_versao="corpus@2026-12-03",
                         limiares={"sustenta": 0.55}, avaliacao_run_id="run-portao")


def test_config_e_contrato_fechado():
    with pytest.raises(ValueError):
        ConfigMotor(**{**CONFIG_V36.model_dump(), "motor": "outro"})
    with pytest.raises(ValueError):
        ConfigMotor(**CONFIG_V36.model_dump(), extra=1)


@pytest.mark.mlflow
def test_pyfunc_predict(mlflow_local):
    v = registrar_motor(CONFIG_V36, mlflow=mlflow_local)
    m = mlflow_local.pyfunc.load_model(f"models:/lexai-motor/{v}")
    saida = m.predict([{"pergunta_sha256": "ab"}])[0]
    assert saida == {"motor": "v36", "versao": "v36@2026-12-08", "llm_modelo": "qwen3:8b",
                     "corpus_versao": "corpus@2026-12-03"}


@pytest.mark.mlflow
def test_registro_com_tags_e_alias_candidato(mlflow_local):
    v = registrar_motor(CONFIG_V36, mlflow=mlflow_local)
    c = mlflow_local.MlflowClient()
    mv = c.get_model_version_by_alias("lexai-motor", "candidato")
    assert str(mv.version) == str(v)
    assert {k: mv.tags[k] for k in ("motor", "versao", "llm_backend", "avaliacao_run_id", "estagio")} == dict(
        motor="v36", versao="v36@2026-12-08", llm_backend="ollama", avaliacao_run_id="run-portao", estagio="candidato")


@pytest.mark.mlflow
def test_motor_registrado_e_resolvido_pelo_worker(mlflow_local):
    """O que o registro grava é o que worker/motores.py lê: tag `motor` da versão com alias em-uso."""
    from worker.motores import resolver_motor

    v = registrar_motor(CONFIG_V36, mlflow=mlflow_local)
    c = mlflow_local.MlflowClient()
    c.set_registered_model_alias("lexai-motor", "em-uso", v)
    escolha = resolver_motor(cliente=c, fixados={}, env={})
    assert (escolha.nome, escolha.origem) == ("v36", "mlflow")
