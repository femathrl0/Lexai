"""Acesso ao PostgreSQL do backend (sem importar bibliotecas de ML).

Inclui: contas, sessões com expiração, consentimentos, tarefas, resultados para reconexão SSE,
a função única de acesso a `trechos_usuario` (exige `conta_id`) e "apagar meus dados" (RNF01).
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from backend.auth import gerar_hash_senha, verificar_senha

TERMOS_VERSAO = "2026-12-07"


def criar_conta(conn: Any, email: str, senha: str) -> str:
    email_norm = email.strip().lower()
    if len(email_norm) > 254 or not re.fullmatch(
        r"[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*"
        r"@(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", email_norm
    ):
        raise ValueError("E-mail inválido.")
    senha_hash = gerar_hash_senha(senha)
    row = conn.execute(
        "INSERT INTO contas (email, senha_hash, termos_versao, termos_aceitos_em) "
        "VALUES (%s, %s, %s, now()) RETURNING id::text",
        (email_norm, senha_hash, TERMOS_VERSAO),
    ).fetchone()
    return str(row[0])


def autenticar_conta(conn: Any, email: str, senha: str) -> str | None:
    email_norm = email.strip().lower()
    row = conn.execute(
        "SELECT id::text, senha_hash FROM contas WHERE email = %s",
        (email_norm,),
    ).fetchone()
    if not row:
        return None
    conta_id, senha_hash = row
    return str(conta_id) if verificar_senha(senha, senha_hash) else None


def criar_sessao(conn: Any, conta_id: str | None, minutos: int = 60) -> tuple[str, datetime]:
    expira = datetime.now(UTC) + timedelta(minutes=minutos)
    row = conn.execute(
        "INSERT INTO sessoes (conta_id, expira_em, aviso_versao) VALUES (%s::uuid, %s, %s) RETURNING id::text",
        (conta_id, expira, TERMOS_VERSAO),
    ).fetchone()
    return str(row[0]), expira


def _token_valido(token_sessao: str) -> bool:
    """O token é o id (uuid) da sessão; qualquer outra coisa é sessão inválida (401), não erro do banco (500)."""
    try:
        uuid.UUID(str(token_sessao))
        return True
    except ValueError:
        return False


def dono_visitante(sessao: str) -> str:
    # UUID aleatório de alta entropia. A fila recebe apenas o identificador derivado.
    return "visitante:" + hashlib.sha256(sessao.encode("ascii")).hexdigest()


def validar_sessao(conn: Any, token_sessao: str) -> str | None:
    if not _token_valido(token_sessao):
        return None
    row = conn.execute(
        "SELECT conta_id::text FROM sessoes WHERE id = %s::uuid AND expira_em > now() AND aviso_versao = %s",
        (token_sessao, TERMOS_VERSAO),
    ).fetchone()
    return (str(row[0]) if row[0] else dono_visitante(str(uuid.UUID(token_sessao)))) if row else None


def revogar_sessao(conn: Any, token_sessao: str) -> None:
    if not _token_valido(token_sessao):
        return
    conn.execute("DELETE FROM sessoes WHERE id = %s::uuid", (token_sessao,))


def registrar_tarefa_e_consentimento(
    conn: Any,
    *,
    tarefa_id: str,
    conta_id: str | None,
    fila: str,
    guardar: bool,
    prazo_exclusao: datetime | None = None,
    original_chave: str | None = None,
    sessao_id: str | None = None,
    expira_em: datetime | None = None,
    entrada_ref: str | None = None,
) -> None:
    conta_param = None if (not conta_id or conta_id == "anonimo" or conta_id.startswith("visitante:")) else conta_id
    conn.execute(
        # A API grava dono e prazo antes de entregar o trabalho à fila.
        "INSERT INTO tarefas (id, conta_id, fila, estado, original_chave, sessao_id, expira_em, entrada_ref) "
        "VALUES (%s, %s::uuid, %s, 'na_fila', %s, %s::uuid, %s, %s)",
        (tarefa_id, conta_param, fila, original_chave, sessao_id, expira_em, entrada_ref),
    )
    if conta_param is not None and guardar and original_chave:
        conn.execute(
            "INSERT INTO consentimentos (conta_id, tarefa_id, guardar, prazo_exclusao) "
            "VALUES (%s::uuid, %s, %s, %s)",
            (conta_param, tarefa_id, guardar, prazo_exclusao),
        )


def verificar_dono_tarefa(conn: Any, tarefa_id: str, conta_id: str) -> bool:
    row = conn.execute(
        "SELECT conta_id::text, sessao_id::text FROM tarefas "
        "WHERE id = %s AND (expira_em IS NULL OR expira_em > now())",
        (tarefa_id,),
    ).fetchone()
    if not row:
        return False
    dono, sessao = row
    return (dono is not None and str(dono) == conta_id) or (
        dono is None and sessao is not None and conta_id == dono_visitante(sessao)
    )


def ler_resultados_desde(conn: Any, tarefa_id: str, ultimo_ordem: int = -1) -> list[dict[str, Any]]:
    """Retorna eventos gravados no banco a partir de `ultimo_ordem` para reconexão do SSE."""
    rows = conn.execute(
        "SELECT ordem, evento FROM resultados WHERE tarefa_id = %s AND ordem > %s ORDER BY ordem ASC",
        (tarefa_id, ultimo_ordem),
    ).fetchall()
    saida: list[dict[str, Any]] = []
    for ordem, ev in rows:
        item = json.loads(ev) if isinstance(ev, str) else dict(ev)
        item.setdefault("_ordem_banco", int(ordem))
        saida.append(item)
    return saida


def ler_trechos_usuario(
    conn: Any, conta_id: str, *, tarefa_id: str | None = None, limite: int = 20
) -> list[dict[str, Any]]:
    """Função única de leitura de `trechos_usuario`: exige `conta_id` não vazio (isolamento LGPD)."""
    if not isinstance(conta_id, str) or not conta_id.strip() or conta_id == "anonimo":
        raise ValueError("conta_id autenticado obrigatório para acessar trechos_usuario.")
    if tarefa_id:
        rows = conn.execute(
            "SELECT id, tarefa_id, parte, texto, posicao FROM trechos_usuario "
            "WHERE conta_id = %s::uuid AND tarefa_id = %s AND (expira_em IS NULL OR expira_em > now()) "
            "ORDER BY id LIMIT %s",
            (conta_id, tarefa_id, limite),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT id, tarefa_id, parte, texto, posicao FROM trechos_usuario "
            "WHERE conta_id = %s::uuid AND (expira_em IS NULL OR expira_em > now()) "
            "ORDER BY id LIMIT %s",
            (conta_id, limite),
        ).fetchall()
    return [
        dict(id=r[0], tarefa_id=r[1], parte=r[2], texto=r[3], posicao=r[4])
        for r in rows
    ]


def apagar_dados_usuario(conn: Any, conta_id: str) -> dict[str, int]:
    """Exclusão SQL. A limpeza externa fica registrada na mesma transação pelo chamador."""
    if not isinstance(conta_id, str) or not conta_id.strip() or conta_id == "anonimo":
        raise ValueError("conta_id autenticado obrigatório para apagar dados.")

    conn.execute("DELETE FROM trechos_usuario WHERE conta_id = %s::uuid", (conta_id,))
    conn.execute(
        "DELETE FROM resultados WHERE tarefa_id IN (SELECT id FROM tarefas WHERE conta_id = %s::uuid)",
        (conta_id,),
    )
    conn.execute("DELETE FROM tarefas WHERE conta_id = %s::uuid", (conta_id,))
    conn.execute("DELETE FROM consentimentos WHERE conta_id = %s::uuid", (conta_id,))
    conn.execute("DELETE FROM sessoes WHERE conta_id = %s::uuid", (conta_id,))
    conn.execute("DELETE FROM contas WHERE id = %s::uuid", (conta_id,))
    return {"conta_removida": 1}
