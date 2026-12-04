"""Falhas das tarefas do Airflow (`on_failure_callback`): uma linha em `falhas.jsonl` e, se ligado, uma issue.

A linha leva só identificadores e o **tipo** do erro: a mensagem da exceção pode trazer texto da pessoa (LGPD).
A issue (`gh issue create`) é uma ação externa: só com `LEXAI_ISSUE_FALHA=1`. Nada aqui levanta exceção.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from orquestracao.etapas import RAIZ

FALHAS = Path(RAIZ) / "dados" / "output" / "airflow" / "falhas.jsonl"
log = logging.getLogger("lexai.airflow")


def linha_falha(contexto: dict) -> dict:
    ti = contexto.get("ti") or contexto.get("task_instance")
    excecao = contexto.get("exception")
    return dict(dag_id=getattr(ti, "dag_id", None), task_id=getattr(ti, "task_id", None),
                run_id=getattr(ti, "run_id", None), tentativa=getattr(ti, "try_number", None),
                erro_tipo=type(excecao).__name__ if excecao is not None else None,
                quando=datetime.now(UTC).isoformat(timespec="seconds"))


def ao_falhar(contexto: dict) -> None:
    try:
        linha = linha_falha(contexto)
        FALHAS.parent.mkdir(parents=True, exist_ok=True)
        with FALHAS.open("a", encoding="utf-8") as f:
            f.write(json.dumps(linha, ensure_ascii=False) + "\n")
        if os.getenv("LEXAI_ISSUE_FALHA") == "1":
            corpo = "\n".join(f"- {k}: {v}" for k, v in linha.items())
            subprocess.run(["gh", "issue", "create", "--title", f"Airflow: {linha['dag_id']}.{linha['task_id']} falhou",
                            "--body", corpo], check=False, timeout=30)
    except Exception:  # noqa: BLE001 - o aviso de falha nunca vira outra falha
        log.warning("falha não registrada", exc_info=True)
