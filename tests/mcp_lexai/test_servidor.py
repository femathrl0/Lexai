"""Servidor MCP com a API simulada: cliente MCP em memória, sem backend, fila ou modelo."""
import json

import anyio
import httpx
import pytest

pytest.importorskip("mcp", reason="instale mcp_lexai/requirements.txt")
from mcp import Client  # noqa: E402

from mcp_lexai import servidor as s  # noqa: E402

EVENTOS = [
    {"seq": 1, "tipo": "status", "etapa": "lendo"},
    {"seq": 2, "tipo": "frase", "ordem": 0, "texto": "O recurso foi desprovido.", "trecho_id": "p1",
     "trecho_texto": "FULANO DE TAL ... nego provimento", "fonte": "seu documento — dispositivo"},
    {"seq": 3, "tipo": "frase", "ordem": 1, "texto": "Há prazo de oito dias.", "trecho_id": "lei:895",
     "trecho_texto": "Art. 895 ...", "fonte": "CLT, Art. 895"},
    {"seq": 4, "tipo": "concluido", "versoes": {}},
]


@pytest.fixture
def api(monkeypatch):
    pedidos = []

    def responder(req: httpx.Request) -> httpx.Response:
        pedidos.append((req.method, req.url.path, req.read()))
        if req.method == "POST":
            return httpx.Response(200, json={"tarefa_id": "abc123"})
        if req.url.path == "/ready":
            return httpx.Response(200, json={"status": "pronto"})
        return httpx.Response(200, text="".join(f"data: {json.dumps(e)}\n\n" for e in EVENTOS))

    monkeypatch.setattr(s, "cliente_http", lambda: httpx.AsyncClient(base_url="http://api",
                                                                     transport=httpx.MockTransport(responder)))
    return pedidos


def chamar(nome, argumentos):
    async def rodar():
        async with Client(s.servidor) as c:
            return await c.call_tool(nome, argumentos)

    return anyio.run(rodar)


def test_lista_as_ferramentas():
    async def rodar():
        async with Client(s.servidor) as c:
            return {t.name for t in (await c.list_tools()).tools}

    assert anyio.run(rodar) == {"verificar_servico", "perguntar", "analisar_documento", "acompanhar_tarefa",
                                  "consultar_processo"}


def test_pergunta_devolve_frases_fontes_e_aviso(api):
    r = chamar("perguntar", {"pergunta": "O que é recurso ordinário?"})
    dados = r.structured_content
    assert not r.is_error and dados["concluido"] and dados["tarefa_id"] == "abc123"
    assert dados["frases"][1] == {"texto": "Há prazo de oito dias.", "fonte": "CLT, Art. 895", "trecho": "Art. 895 ..."}
    assert any("não substitui advogado" in a for a in dados["avisos"])


def test_documento_nao_e_guardado_nem_tem_trecho_ou_nome_expostos(api, tmp_path):
    arquivo = tmp_path / "fulano_de_tal.pdf"
    arquivo.write_bytes(b"%PDF-1.4")
    r = chamar("analisar_documento", {"caminho": str(arquivo)})
    assert "FULANO" not in json.dumps(r.structured_content)
    corpo = api[0][2]
    assert b'name="guardar"\r\n\r\nfalse' in corpo and b"fulano_de_tal" not in corpo


def test_caminho_inexistente_e_recusado_sem_chamar_a_api(api):
    assert chamar("analisar_documento", {"caminho": "/nao/existe.pdf"}).is_error and api == []


def test_api_fora_do_ar_explica_como_subir(monkeypatch):
    def cair(req):
        raise httpx.ConnectError("recusado")

    monkeypatch.setattr(s, "cliente_http", lambda: httpx.AsyncClient(base_url="http://api",
                                                                     transport=httpx.MockTransport(cair)))
    r = chamar("perguntar", {"pergunta": "O que é FGTS?"})
    assert r.is_error and "make backend" in r.content[0].text


# ------------------------------------------------- API com sessão obrigatória (tarefa pertence à sessão que a criou)
@pytest.fixture
def api_com_sessao(monkeypatch):
    estado = {"sessoes": 0, "dono": {}, "pedidos": []}

    def responder(req: httpx.Request) -> httpx.Response:
        estado["pedidos"].append((req.method, req.url.path))
        if req.url.path == "/auth/termos":
            return httpx.Response(200, json={"versao": "v-teste", "texto": "..."})
        if req.url.path in ("/auth/visitante", "/auth/login"):
            corpo = json.loads(req.read())
            if req.url.path == "/auth/visitante" and corpo.get("termos_versao") != "v-teste":
                return httpx.Response(400, json={"detail": "aceite a versão atual"})
            estado["sessoes"] += 1
            return httpx.Response(200, json={"conta_id": None},
                                  headers={"set-cookie": f"lexai_sessao=tok{estado['sessoes']}; HttpOnly; Path=/"})
        token = req.headers.get("authorization", "").removeprefix("Bearer ")
        if not token:
            return httpx.Response(401, json={"detail": "Inicie uma sessão após ler o aviso de privacidade."})
        if req.method == "POST":
            estado["dono"]["abc123"] = token
            return httpx.Response(200, json={"tarefa_id": "abc123"})
        if estado["dono"].get("abc123") != token:
            return httpx.Response(404, json={"detail": "tarefa não encontrada"})
        return httpx.Response(200, text="".join(f"data: {json.dumps(e)}\n\n" for e in EVENTOS))

    def cliente():
        cab = {"Authorization": f"Bearer {s._sessao['token']}"} if s._sessao.get("token") else None
        return httpx.AsyncClient(base_url="http://api", transport=httpx.MockTransport(responder), headers=cab)

    monkeypatch.setattr(s, "_sessao", {})
    monkeypatch.setattr(s, "cliente_http", cliente)
    for var in ("LEXAI_EMAIL", "LEXAI_SENHA", "LEXAI_ACEITAR_TERMOS"):
        monkeypatch.delenv(var, raising=False)
    return estado


def test_sem_sessao_configurada_explica_o_que_definir(api_com_sessao):
    r = chamar("perguntar", {"pergunta": "O que é recurso ordinário?"})
    assert r.is_error and "LEXAI_ACEITAR_TERMOS" in r.content[0].text and api_com_sessao["sessoes"] == 0


def test_visitante_com_termos_aceitos_pergunta_e_reaproveita_a_sessao(api_com_sessao, monkeypatch):
    monkeypatch.setenv("LEXAI_ACEITAR_TERMOS", "1")
    r = chamar("perguntar", {"pergunta": "O que é recurso ordinário?"})
    assert not r.is_error and r.structured_content["concluido"]
    # outra chamada (acompanhar a mesma tarefa) usa a mesma sessão: sem ela, a API não acharia a tarefa
    r2 = chamar("acompanhar_tarefa", {"tarefa_id": "abc123"})
    assert not r2.is_error and r2.structured_content["concluido"] and api_com_sessao["sessoes"] == 1
    assert ("GET", "/auth/termos") in api_com_sessao["pedidos"]


def test_conta_entra_com_email_e_senha(api_com_sessao, monkeypatch):
    monkeypatch.setenv("LEXAI_EMAIL", "pessoa@exemplo.com")
    monkeypatch.setenv("LEXAI_SENHA", "segredo")
    r = chamar("perguntar", {"pergunta": "O que é aviso prévio?"})
    assert not r.is_error and ("POST", "/auth/login") in api_com_sessao["pedidos"]
    assert ("POST", "/auth/visitante") not in api_com_sessao["pedidos"]
