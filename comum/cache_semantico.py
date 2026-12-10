"""Chaves do cache semântico no Redis e a limpeza delas (usadas pelo worker e pela limpeza de privacidade do backend).

Sem numpy nem modelos: o backend importa este módulo (`tests/backend/test_sem_ml.py`). A busca por similaridade fica
no worker (`worker/evidencia/cache_semantico.py`).

Cada entrada nasce de UMA tarefa (pergunta) de UM dono e guarda só fontes jurídicas (lei, súmula, decisão pública),
nunca trechos do documento da pessoa. Mesmo assim ela é tratada como dado da tarefa: some quando a tarefa é apagada
(prazo, fim da sessão sem opt-in ou "apagar meus dados"), pelo mesmo caminho de `trechos_usuario`.

    cache_semantico:entrada:{tarefa}:{n}  HASH  vetor, valor, grupo, dono, criada   (TTL: o prazo da tarefa)
    cache_semantico:grupo:{impressao}:{a} ZSET  entrada → criada   (perguntas com a mesma configuração e assinatura)
    cache_semantico:dono:{dono}           SET   entradas do dono   (para o "apagar meus dados")
"""
from __future__ import annotations

PREFIXO = "cache_semantico"


def chave_entrada(tarefa_id: str, n: str) -> str:
    return f"{PREFIXO}:entrada:{tarefa_id}:{n}"


def chave_grupo(impressao: str, assinatura_hash: str) -> str:
    return f"{PREFIXO}:grupo:{impressao}:{assinatura_hash}"


def chave_dono(dono: str) -> str:
    return f"{PREFIXO}:dono:{dono}"


def _texto(valor) -> str:
    return valor.decode() if isinstance(valor, bytes) else valor


def _apagar_entradas(redis, entradas) -> int:
    apagadas = 0
    for entrada in entradas:
        entrada = _texto(entrada)
        grupo = redis.hget(entrada, "grupo")
        if grupo is not None:
            redis.zrem(_texto(grupo), entrada)
        apagadas += int(redis.delete(entrada))
    return apagadas


def apagar_tarefa(redis, tarefa_id: str, dono: str | None = None) -> int:
    """Apaga as entradas criadas pela pergunta `tarefa_id` (limpeza por tarefa)."""
    if not tarefa_id:
        return 0
    entradas = list(redis.scan_iter(match=chave_entrada(tarefa_id, "*")))
    if dono and entradas:
        redis.srem(chave_dono(dono), *entradas)
    return _apagar_entradas(redis, entradas)


def apagar_dono(redis, dono: str) -> int:
    """Apaga todas as entradas criadas pelas perguntas de `dono` ("apagar meus dados" e limpeza da conta)."""
    if not dono:
        return 0
    apagadas = _apagar_entradas(redis, redis.smembers(chave_dono(dono)))
    redis.delete(chave_dono(dono))
    return apagadas
