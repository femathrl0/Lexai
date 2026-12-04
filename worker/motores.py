"""Os dois motores de resposta atrás de uma chave (MVP de 11/12).

- `agentes` (motor B): Triagem → Pesquisa → Análise → Comunicação → Validação (`worker/evidencia/agentes/`).
- `v36` (motor A): o motor v3.6 da Laysa (`worker/evidencia/servico.py`, `executar_pergunta_streaming`).

Qual responde é decidido no registro, não no código: o alias `em-uso` do modelo `lexai-motor` no MLflow aponta para a
versão escolhida pelo portão (`avaliacao/portao_motores.py`) e aprovada pelo Felipe. `resolver_motor` segue esta ordem
e nunca levanta:

1. `LEXAI_MOTOR_FORCAR` — emergência e teste ponta a ponta de cada motor;
2. alias `em-uso` de `lexai-motor` no MLflow (tag `motor` da versão);
3. `worker/modelos/em_uso.yml` (entrada `lexai-motor`), quando o MLflow não está no ar;
4. `LEXAI_MOTOR` do `.env`;
5. `agentes`.

Valor fora de `MOTORES` é ignorado com aviso no log, e a resolução passa para a fonte seguinte.
"""
from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from dataclasses import dataclass

MOTORES = ("agentes", "v36")
MODELO_MOTOR = "lexai-motor"
PADRAO = "agentes"

log = logging.getLogger("worker.motores")


@dataclass(frozen=True)
class MotorEscolhido:
    nome: str
    versao: str
    origem: str  # forcado | mlflow | fixado | env | padrao


def _valido(nome: str | None, origem: str) -> bool:
    if nome is None:
        return False
    if nome not in MOTORES:
        log.warning("motor desconhecido ignorado", extra={"motor": nome, "origem": origem})
        return False
    return True


def _do_mlflow(cliente) -> MotorEscolhido | None:
    if cliente is None:
        return None
    try:
        from worker.modelos.registro import ALIAS_EM_USO

        mv = cliente.get_model_version_by_alias(MODELO_MOTOR, ALIAS_EM_USO)
    except Exception:  # noqa: BLE001 - sem registro ou sem alias: fonte seguinte
        return None
    nome = (mv.tags or {}).get("motor")
    return MotorEscolhido(nome, str(mv.version), "mlflow") if _valido(nome, "mlflow") else None


def resolver_motor(cliente=None, fixados: dict | None = None, env: Mapping[str, str] = os.environ) -> MotorEscolhido:
    forcado = env.get("LEXAI_MOTOR_FORCAR")
    if forcado and _valido(forcado, "forcado"):
        return MotorEscolhido(forcado, "-", "forcado")
    if cliente is None and fixados is None:  # caminho do worker: consulta o MLflow do .env (health check de 3 s)
        from worker.modelos.registro import _cliente_mlflow

        cliente = _cliente_mlflow(env.get("MLFLOW_TRACKING_URI"))
    escolhido = _do_mlflow(cliente)
    if escolhido is not None:
        return escolhido
    if fixados is None:
        from worker.modelos.registro import FIXADOS

        fixados = FIXADOS
    cfg = fixados.get(MODELO_MOTOR) or {}
    if _valido(cfg.get("motor"), "fixado"):
        return MotorEscolhido(cfg["motor"], str(cfg.get("versao", "-")), "fixado")
    do_env = env.get("LEXAI_MOTOR")
    if do_env and _valido(do_env, "env"):
        return MotorEscolhido(do_env, "-", "env")
    return MotorEscolhido(PADRAO, "-", "padrao")
