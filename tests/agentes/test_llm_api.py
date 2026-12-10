"""LLM por API compatível com OpenAI (servidor hospedado): mesma interface do Ollama e só texto mascarado sai."""
import json
import re

import pytest
from pydantic import BaseModel

from worker.evidencia.agentes import llm as llm_mod
from worker.evidencia.agentes.analise import AgenteAnalise
from worker.evidencia.agentes.comunicacao import AgenteComunicacao
from worker.evidencia.agentes.llm import ClienteAPI, ClienteOllama, cliente_llm
from worker.evidencia.agentes.orquestrador import Orquestrador
from worker.evidencia.agentes.pesquisa import AgentePesquisa
from worker.evidencia.agentes.triagem import AgenteTriagem
from worker.evidencia.agentes.validacao import AgenteValidacao

from .fakes import BuscadorFalso, VerificadorFalso

CPF = "123.456.789-09"


def _resposta(corpo):
    """Responde como a API, conforme o esquema pedido (o nome do esquema é o do modelo pydantic)."""
    nome = corpo["response_format"]["json_schema"]["name"]
    usuario = corpo["messages"][-1]["content"]
    if nome == "ExplicacaoLLM":
        conteudo = dict(frases=[dict(texto="O empregador paga as verbas em até dez dias.", trecho="T1")])
    elif nome == "ComunicacaoLLM":
        conteudo = dict(frases=[dict(ordem=int(o), texto=t) for o, t in re.findall(r"^(\d+)\. (.*)$", usuario, re.M)])
    else:
        conteudo = dict(consulta="verbas rescisórias art. 477")
    return dict(choices=[dict(message=dict(content=json.dumps(conteudo)))],
                usage=dict(prompt_tokens=50, completion_tokens=7))


def montar_com(cliente):
    return Orquestrador(AgenteTriagem(), AgentePesquisa(BuscadorFalso(), llm=cliente), AgenteAnalise(cliente),
                        AgenteComunicacao(cliente), AgenteValidacao(VerificadorFalso()))


def test_api_recebe_so_texto_mascarado(monkeypatch):
    enviados = []
    monkeypatch.setattr(llm_mod, "_post_json", lambda url, corpo, cab, t: enviados.append(corpo) or _resposta(corpo))
    orq = montar_com(ClienteAPI("qwen/qwen3-8b", "https://x/v1", "k"))
    estado = orq.responder(f"Meu CPF é {CPF}, quanto tempo a empresa tem para pagar a rescisão?")
    assert enviados and estado.resposta.frases
    assert not any(CPF in json.dumps(c, ensure_ascii=False) for c in enviados)


class Modelo(BaseModel):
    x: int


def test_uso_da_api(monkeypatch):
    chamadas = []

    def post(url, corpo, cab, t):
        chamadas.append((url, cab))
        return dict(choices=[dict(message=dict(content='{"x": 1}'))], usage=dict(prompt_tokens=50, completion_tokens=7))

    monkeypatch.setattr(llm_mod, "_post_json", post)
    c = ClienteAPI("qwen/qwen3-8b", "https://x/v1/", "segredo")
    assert c.gerar("s", "u", Modelo).x == 1
    assert c.uso["tokens_saida"] == 7 and c.uso["prompt_tokens"] == 50 and c.uso["tentativas"] == 1
    assert chamadas[0][0] == "https://x/v1/chat/completions"
    assert chamadas[0][1]["Authorization"] == "Bearer segredo"


def test_api_sem_raciocinio(monkeypatch):
    """Igual ao `think=False` do Ollama: com o raciocínio ligado, o Qwen3 gasta os `max_tokens` pensando,
    a resposta volta vazia (`content=None`) e cada chamada fica cerca de 4 vezes mais lenta."""
    enviados = []
    monkeypatch.setattr(llm_mod, "_post_json", lambda url, corpo, cab, t: enviados.append(corpo)
                        or dict(choices=[dict(message=dict(content='{"x": 1}'))], usage={}))
    ClienteAPI("qwen/qwen3-32b", "https://x/v1", "k").gerar("s", "u", Modelo)
    assert enviados[0]["reasoning"] == {"enabled": False}


def test_chave_nao_aparece_no_repr():
    assert "segredo" not in repr(ClienteAPI("m", "https://x/v1", "segredo"))


def test_cliente_llm_escolhe_pelo_backend():
    env = dict(LLM_BACKEND="api", LLM_API_MODELO="qwen/qwen3-8b", LLM_API_URL="https://x/v1", LLM_API_CHAVE="k")
    c = cliente_llm(env=env)
    assert isinstance(c, ClienteAPI) and c.modelo == "qwen/qwen3-8b"
    assert isinstance(cliente_llm(env={}), ClienteOllama)
    assert cliente_llm(modelo="qwen3:8b", env={}).modelo == "qwen3:8b"


def test_api_sem_chave_falha_claro():
    with pytest.raises(RuntimeError, match="LLM_API_CHAVE ausente"):
        cliente_llm(env=dict(LLM_BACKEND="api", LLM_API_MODELO="m", LLM_API_URL="https://x/v1"))


class _Consulta(BaseModel):
    consulta: str


def _http(codigo, retry_after=None):
    import email.message
    import urllib.error

    cab = email.message.Message()
    if retry_after is not None:
        cab["Retry-After"] = retry_after
    return urllib.error.HTTPError("https://api/chat/completions", codigo, "erro", cab, None)


def _cliente_com(monkeypatch, erros):
    """A API devolve os `erros` em sequência e depois responde; as esperas ficam registradas, sem dormir."""
    chamadas, esperas = [], []

    def post(url, corpo, cab, t):
        chamadas.append(1)
        if len(chamadas) <= len(erros):
            raise erros[len(chamadas) - 1]
        return _resposta(corpo)

    monkeypatch.setattr(llm_mod, "_post_json", post)
    monkeypatch.setattr(llm_mod.time, "sleep", esperas.append)
    return ClienteAPI("qwen/qwen3-32b", "https://api", "chave"), chamadas, esperas


def test_api_tenta_de_novo_quando_o_provedor_limita(monkeypatch):
    """429 (limite do provedor) e 502/503 são passageiros: espera e tenta de novo, em vez de derrubar a pergunta."""
    cliente, chamadas, esperas = _cliente_com(monkeypatch, [_http(429), _http(502), _http(429, retry_after="7")])
    assert cliente.gerar("s", "u", _Consulta).consulta == "verbas rescisórias art. 477"
    assert len(chamadas) == 4 and esperas == [2, 4, 7]


def test_api_desiste_depois_das_tentativas(monkeypatch):
    import urllib.error

    cliente, chamadas, _ = _cliente_com(monkeypatch, [_http(429)] * 10)
    with pytest.raises(urllib.error.HTTPError):
        cliente.gerar("s", "u", _Consulta)
    assert len(chamadas) == llm_mod.TENTATIVAS_API


def test_api_nao_repete_erro_do_pedido(monkeypatch):
    import urllib.error

    cliente, chamadas, esperas = _cliente_com(monkeypatch, [_http(400)])
    with pytest.raises(urllib.error.HTTPError):
        cliente.gerar("s", "u", _Consulta)
    assert len(chamadas) == 1 and esperas == []
