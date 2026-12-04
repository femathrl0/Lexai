"""Cliente mínimo do Ollama com saída estruturada (JSON Schema) e uma nova tentativa fora do contrato."""
from __future__ import annotations

import json
import os
import urllib.request
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

M = TypeVar("M", bound=BaseModel)


class LLM(Protocol):
    modelo: str

    def gerar(self, sistema: str, usuario: str, formato: type[M]) -> M: ...


class SaidaForaDoContrato(RuntimeError):
    pass


def _ms(ns: int | float | None) -> float:
    return round((ns or 0) / 1e6, 1)


class ClienteOllama:
    def __init__(self, modelo: str | None = None, host: str | None = None, timeout: float = 300):
        self.modelo = modelo or os.getenv("LLM_MODELO", "qwen3:8b")
        self.host = (host or os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")).rstrip("/")
        self.timeout = timeout
        # Mesmas opções da geração herdada (worker/evidencia/explicador.py), para comparabilidade.
        self.opcoes = dict(temperature=0, seed=42, num_ctx=16384, num_predict=1500)
        # Uso da última chamada a `gerar`, somado entre as tentativas (a que falhou também custou tempo e tokens).
        self.uso: dict[str, int | float] = {}

    def _chamar(self, sistema: str, usuario: str, schema: dict) -> tuple[str, dict]:
        corpo = dict(model=self.modelo, stream=False, think=False, format=schema, options=self.opcoes,
                     messages=[dict(role="system", content=sistema), dict(role="user", content=usuario)])
        req = urllib.request.Request(f"{self.host}/api/chat", data=json.dumps(corpo).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            resposta = json.loads(r.read())
        return resposta["message"]["content"], resposta

    def gerar(self, sistema: str, usuario: str, formato: type[M]) -> M:
        schema = formato.model_json_schema()
        uso: dict[str, int | float] = dict(prompt_tokens=0, tokens_saida=0, duracao_ms=0.0, carga_ms=0.0,
                                           tentativas=0, falhas_esquema=0)
        self.uso = uso
        erro = None
        for _ in range(2):  # manual: "LLM devolve saída fora do contrato → refaz uma vez"
            texto, meta = self._chamar(sistema, usuario, schema)
            uso["tentativas"] += 1
            uso["prompt_tokens"] += meta.get("prompt_eval_count") or 0
            uso["tokens_saida"] += meta.get("eval_count") or 0
            uso["duracao_ms"] = round(uso["duracao_ms"] + _ms(meta.get("total_duration")), 1)
            uso["carga_ms"] = round(uso["carga_ms"] + _ms(meta.get("load_duration")), 1)
            try:
                return formato.model_validate_json(texto)
            except ValidationError as e:
                uso["falhas_esquema"] += 1
                erro = e
        raise SaidaForaDoContrato(str(erro))
