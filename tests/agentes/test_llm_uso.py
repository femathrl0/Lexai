"""Uso da LLM (tokens, duração, tentativas) guardado no rastro dos agentes, sem rede."""
from pydantic import BaseModel

from worker.evidencia.agentes.llm import ClienteOllama

from .fakes import LLMFalsa, sistema
from .test_fluxo import BOA, PERGUNTA

# Metadados como o Ollama devolve em /api/chat (durações em nanossegundos).
META = dict(prompt_eval_count=100, eval_count=20, total_duration=2_000_000_000, load_duration=100_000_000)


class Modelo(BaseModel):
    x: int


def test_uso_soma_tentativas(monkeypatch):
    c = ClienteOllama(modelo="m")
    respostas = iter([("{ruim", META), ('{"x": 1}', META)])
    monkeypatch.setattr(c, "_chamar", lambda *a: next(respostas))
    c.gerar("s", "u", Modelo)
    assert c.uso == dict(prompt_tokens=200, tokens_saida=40, duracao_ms=4000.0, carga_ms=200.0,
                         tentativas=2, falhas_esquema=1)


def test_uso_recomeca_a_cada_chamada(monkeypatch):
    c = ClienteOllama(modelo="m")
    monkeypatch.setattr(c, "_chamar", lambda *a: ('{"x": 1}', META))
    c.gerar("s", "u", Modelo)
    c.gerar("s", "u", Modelo)
    assert c.uso["tentativas"] == 1 and c.uso["tokens_saida"] == 20


def test_metadados_ausentes_valem_zero(monkeypatch):
    c = ClienteOllama(modelo="m")
    monkeypatch.setattr(c, "_chamar", lambda *a: ('{"x": 1}', {}))
    c.gerar("s", "u", Modelo)
    assert c.uso == dict(prompt_tokens=0, tokens_saida=0, duracao_ms=0.0, carga_ms=0.0, tentativas=1, falhas_esquema=0)


class LLMComUso(LLMFalsa):
    uso = dict(prompt_tokens=200, tokens_saida=40, duracao_ms=4000.0, carga_ms=200.0, tentativas=2, falhas_esquema=1)


def test_analise_e_comunicacao_levam_uso_no_rastro():
    orq, _, _ = sistema([BOA])
    llm = LLMComUso([BOA])
    orq.agentes["analise"].llm = llm
    orq.agentes["comunicacao"].llm = llm
    estado = orq.responder(PERGUNTA)
    dados = {m.de: m.dados for m in estado.rastro.mensagens if m.tipo != "pedido"}
    assert dados["analise"]["llm"]["tokens_saida"] == 40
    assert dados["comunicacao"]["llm"]["falhas_esquema"] == 1


def test_llm_sem_uso_continua_funcionando():
    orq, _, _ = sistema([BOA])
    estado = orq.responder(PERGUNTA)
    dados = {m.de: m.dados for m in estado.rastro.mensagens if m.tipo != "pedido"}
    assert dados["analise"]["llm"] == {}
