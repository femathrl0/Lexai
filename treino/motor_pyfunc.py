"""`lexai-motor` no registro do MLflow (F4): a configuração congelada de um motor de resposta, como pyfunc.

O pyfunc **não serve respostas**: quem responde é o worker (`worker/motores.py`), que lê a tag `motor` da versão com o
alias `em-uso`. O modelo registrado guarda, de forma imutável e auditável, *o que* aquela versão é: motor, LLM e
backend, hashes dos prompts, versão do corpus, limiares e a execução de avaliação que a justificou. `predict` devolve
essa identificação, para que uma chamada ao modelo (ou o `mlflow models serve`) diga qual configuração está ativa.

    from treino.motor_pyfunc import ConfigMotor, registrar_motor
    versao = registrar_motor(ConfigMotor(motor="v36", ...))   # alias candidato, tag estagio=candidato

    uv run python -m treino.motor_pyfunc --decisao decisao.json --saida motor_registrado.json   # DAG lexai_motor

A CLI registra o vencedor do portão (`avaliacao/portao_motores.py`); no desvio, não registra nada e sai com 1.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from collections.abc import Mapping
from datetime import date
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


def config_da_decisao(decisao: dict, env: Mapping[str, str] = os.environ) -> ConfigMotor:
    """A configuração do vencedor do portão: prompts, LLM e limiares em vigor agora, e a execução do portão."""
    from avaliacao.rodar_avaliacao import prompt_sha256
    from worker.modelos.registro import FIXADOS

    motor = decisao["vencedor"]
    api = env.get("LLM_BACKEND") == "api"
    nli = (FIXADOS.get("verificador_nli") or {}).get("limiares") or {}
    return ConfigMotor(
        motor=motor, versao=f"{motor}@{date.today():%Y-%m-%d}", llm_backend="api" if api else "ollama",
        llm_modelo=(env.get("LLM_API_MODELO") if api else env.get("LLM_MODELO")) or "qwen3:8b",
        prompts={"prompt": prompt_sha256(motor)},
        corpus_versao=env.get("LEXAI_CORPUS_VERSAO") or "desconhecida",
        limiares={k: float(v) for k, v in nli.items() if isinstance(v, int | float)},
        avaliacao_run_id=decisao["run_id"])


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--decisao", type=Path, required=True)
    ap.add_argument("--saida", type=Path, required=True)
    a = ap.parse_args(argv)
    decisao = json.loads(a.decisao.read_text(encoding="utf-8"))
    if decisao.get("desvio"):
        print(f"desvio no portão ({decisao.get('motivo')}): nenhum candidato registrado")
        sys.exit(1)
    versao = registrar_motor(config_da_decisao(decisao))
    a.saida.write_text(json.dumps({"versao": versao, "motor": decisao["vencedor"]}), encoding="utf-8")
    print(versao)


if __name__ == "__main__":
    main()
