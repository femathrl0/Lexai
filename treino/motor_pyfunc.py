"""`lexai-motor` no registro do MLflow (F4): a configuração congelada de um motor de resposta, como pyfunc.

O pyfunc **não serve respostas**: quem responde é o worker (`worker/motores.py`), que lê a tag `motor` da versão com o
alias `em-uso`. O modelo registrado guarda, de forma imutável e auditável, *o que* aquela versão é: motor, LLM e
backend, hashes dos prompts, versão do corpus, limiares e a execução de avaliação que a justificou. `predict` devolve
essa identificação, para que uma chamada ao modelo (ou o `mlflow models serve`) diga qual configuração está ativa.

    from treino.motor_pyfunc import ConfigMotor, registrar_motor
    versao = registrar_motor(ConfigMotor(motor="v36", ...))   # alias candidato, tag estagio=candidato
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Literal

from contratos.base import Contrato

MODELO = "lexai-motor"
EXEMPLO = [{"pergunta_sha256": "0" * 64}]


class ConfigMotor(Contrato):
    motor: Literal["agentes", "v36"]
    versao: str
    llm_backend: Literal["ollama", "api"]
    llm_modelo: str
    prompts: dict[str, str]  # id do prompt → sha256
    corpus_versao: str
    limiares: dict[str, float]
    avaliacao_run_id: str


def _classe_pyfunc():
    import mlflow.pyfunc

    class MotorLexai(mlflow.pyfunc.PythonModel):
        def load_context(self, context) -> None:
            self.config = ConfigMotor.model_validate_json(Path(context.artifacts["config"]).read_text(encoding="utf-8"))

        def predict(self, context, model_input, params=None):
            c = self.config
            ident = dict(motor=c.motor, versao=c.versao, llm_modelo=c.llm_modelo, corpus_versao=c.corpus_versao)
            n = len(model_input) if hasattr(model_input, "__len__") else 1
            return [dict(ident) for _ in range(n)]

    return MotorLexai


def registrar_motor(config: ConfigMotor, mlflow=None) -> str:
    """Registra a configuração como nova versão de `lexai-motor`, com alias e tag `candidato`. Devolve a versão."""
    if mlflow is None:
        from treino.comum import iniciar_mlflow

        mlflow = iniciar_mlflow("lexai-motor")
    with tempfile.TemporaryDirectory() as tmp:
        arq = Path(tmp) / "config.json"
        arq.write_text(json.dumps(config.model_dump(), ensure_ascii=False, indent=2), encoding="utf-8")
        with mlflow.start_run(run_name=f"registro-{config.versao}"):
            info = mlflow.pyfunc.log_model(name="motor", python_model=_classe_pyfunc()(), artifacts={"config": str(arq)},
                                           registered_model_name=MODELO, input_example=EXEMPLO)
    versao = str(info.registered_model_version)
    cliente = mlflow.MlflowClient()
    tags = dict(motor=config.motor, versao=config.versao, llm_backend=config.llm_backend,
                avaliacao_run_id=config.avaliacao_run_id, estagio="candidato")
    for k, v in tags.items():
        cliente.set_model_version_tag(MODELO, versao, k, v)
    cliente.set_registered_model_alias(MODELO, "candidato", versao)
    return versao
