"""Clientes de LLM dos agentes, com saída estruturada (JSON Schema) e uma nova tentativa fora do contrato.

- `ClienteOllama`: o modelo local (M4).
- `ClienteAPI`: API compatível com OpenAI (`/chat/completions`), para o servidor hospedado, com o mesmo modelo.
  **Só recebe texto já mascarado pela Triagem**: os agentes montam o prompt com `pergunta_sanitizada` e com trechos
  do corpus ou do documento já mascarados (tests/agentes/test_llm_api.py prova que o CPF não sai).

`cliente_llm()` escolhe pelo `LLM_BACKEND` (`ollama`, o padrão, ou `api`).
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Mapping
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


class _ComContrato:
    """`gerar` comum: valida a saída no esquema, refaz uma vez e soma o uso das tentativas em `self.uso`
    (a tentativa que falhou também custou tempo e tokens)."""

    uso: dict[str, int | float]

    def _chamar(self, sistema: str, usuario: str, schema: dict) -> tuple[str, dict]:
        """Devolve (conteúdo, metadados no formato do Ollama: prompt_eval_count, eval_count, durações em ns)."""
        raise NotImplementedError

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


class ClienteOllama(_ComContrato):
    def __init__(self, modelo: str | None = None, host: str | None = None, timeout: float = 300):
        self.modelo = modelo or os.getenv("LLM_MODELO", "qwen3:8b")
        self.host = (host or os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")).rstrip("/")
        self.timeout = timeout
        # Mesmas opções da geração herdada (worker/evidencia/explicador.py), para comparabilidade.
        self.opcoes = dict(temperature=0, seed=42, num_ctx=16384, num_predict=1500)
        self.uso = {}

    def _chamar(self, sistema: str, usuario: str, schema: dict) -> tuple[str, dict]:
        corpo = dict(model=self.modelo, stream=False, think=False, format=schema, options=self.opcoes,
                     messages=[dict(role="system", content=sistema), dict(role="user", content=usuario)])
        req = urllib.request.Request(f"{self.host}/api/chat", data=json.dumps(corpo).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            resposta = json.loads(r.read())
        return resposta["message"]["content"], resposta


def _post_json(url: str, corpo: dict, cabecalhos: dict, timeout: float) -> dict:
    """Ponto único de rede da API (trocado nos testes)."""
    req = urllib.request.Request(url, data=json.dumps(corpo).encode(),
                                 headers={"Content-Type": "application/json", **cabecalhos})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


TENTATIVAS_API = 4
PASSAGEIROS = {429, 502, 503, 504}  # limite do provedor e gateway: passam sozinhos
ESPERA_MAXIMA_S = 20


def _post_com_novas_tentativas(url: str, corpo: dict, cabecalhos: dict, timeout: float) -> dict:
    """Erro passageiro da API (o provedor do OpenRouter limita com 429) espera e tenta de novo: 2, 4, 8 s, ou o
    `Retry-After` do provedor (até 20 s). Erro do pedido (400, 401...) sobe na hora."""
    for tentativa in range(1, TENTATIVAS_API + 1):
        try:
            return _post_json(url, corpo, cabecalhos, timeout)
        except urllib.error.HTTPError as erro:
            if erro.code not in PASSAGEIROS or tentativa == TENTATIVAS_API:
                raise
            pedido = (erro.headers or {}).get("Retry-After")
            espera = float(pedido) if pedido and pedido.replace(".", "", 1).isdigit() else 2 ** tentativa
            time.sleep(min(espera, ESPERA_MAXIMA_S))
    raise AssertionError("inalcançável")


class ClienteAPI(_ComContrato):
    """LLM por API compatível com OpenAI (OpenRouter ou equivalente), com o mesmo modelo do M4."""

    def __init__(self, modelo: str, url: str, chave: str, timeout: float = 300):
        self.modelo = modelo
        self.url = url.rstrip("/")
        self._chave = chave
        self.timeout = timeout
        # `reasoning` desligado = `think=False` do Ollama. Ligado, o Qwen3 gasta os `max_tokens` pensando: a resposta
        # volta vazia (`content=None`, saída fora do contrato) e cada chamada fica cerca de 4 vezes mais lenta.
        self.opcoes = dict(temperature=0, seed=42, max_tokens=1500, reasoning=dict(enabled=False))
        self.uso = {}

    def __repr__(self) -> str:  # a chave nunca vai para log nem traceback
        return f"ClienteAPI(modelo={self.modelo!r}, url={self.url!r})"

    def _chamar(self, sistema: str, usuario: str, schema: dict) -> tuple[str, dict]:
        corpo = dict(model=self.modelo, **self.opcoes,
                     messages=[dict(role="system", content=sistema), dict(role="user", content=usuario)],
                     response_format=dict(type="json_schema",
                                          json_schema=dict(name=schema.get("title", "saida"), schema=schema)))
        t0 = time.perf_counter()
        r = _post_com_novas_tentativas(f"{self.url}/chat/completions", corpo, {"Authorization": f"Bearer {self._chave}"},
                                       self.timeout)
        u = r.get("usage") or {}
        meta = dict(prompt_eval_count=u.get("prompt_tokens"), eval_count=u.get("completion_tokens"),
                    total_duration=(time.perf_counter() - t0) * 1e9, load_duration=0)
        return r["choices"][0]["message"]["content"], meta


def cliente_llm(modelo: str | None = None, env: Mapping[str, str] = os.environ) -> LLM:
    """`LLM_BACKEND=api` → ClienteAPI(LLM_API_MODELO, LLM_API_URL, LLM_API_CHAVE); senão, o Ollama local."""
    if env.get("LLM_BACKEND", "ollama") == "api":
        if not env.get("LLM_API_CHAVE"):
            raise RuntimeError("LLM_API_CHAVE ausente")
        return ClienteAPI(env.get("LLM_API_MODELO") or modelo or "qwen/qwen3-8b", env["LLM_API_URL"], env["LLM_API_CHAVE"])
    return ClienteOllama(modelo or env.get("LLM_MODELO"))
