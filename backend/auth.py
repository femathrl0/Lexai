"""Autenticação com Argon2, sessões que expiram e limite de tentativas no Redis (RNF01)."""
from __future__ import annotations

import hashlib
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_HASHER = PasswordHasher()


def gerar_hash_senha(senha: str) -> str:
    if len(senha) < 8:
        raise ValueError("A senha deve ter pelo menos 8 caracteres.")
    return _HASHER.hash(senha)


def verificar_senha(senha: str, senha_hash: str) -> bool:
    try:
        return bool(_HASHER.verify(senha_hash, senha))
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def extrair_bearer(autorizacao: str | None) -> str | None:
    if not autorizacao:
        return None
    partes = autorizacao.strip().split(None, 1)
    if len(partes) == 2 and partes[0].lower() == "bearer":
        return partes[1].strip()
    return None


def dependencias_auth_disponiveis(config: Any) -> bool:
    return bool(getattr(config, "database_url", "").strip())


def chave_limite(identificador: str) -> str:
    return "auth:limite:" + hashlib.sha256(identificador.strip().lower().encode("utf-8")).hexdigest()


def verificar_limite(redis, identificador: str, limite: int) -> None:
    from fastapi import HTTPException

    if int(redis.get(chave_limite(identificador)) or 0) >= limite:
        raise HTTPException(status_code=429, detail="Muitas tentativas. Aguarde alguns minutos.")


def limitar_tentativas(redis, identificador: str, *, limite: int = 5, janela: int = 900) -> None:
    """Contador compartilhado entre processos; transação evita perder a expiração."""
    from fastapi import HTTPException

    chave = chave_limite(identificador)
    with redis.pipeline(transaction=True) as pipe:
        pipe.incr(chave)
        pipe.expire(chave, janela, nx=True)
        total, _ = pipe.execute()
    if total > limite:
        raise HTTPException(status_code=429, detail="Muitas tentativas. Aguarde alguns minutos.")
