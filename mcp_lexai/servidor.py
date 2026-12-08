"""Ferramentas MCP do Lexai. Para perguntas e documentos é um cliente fino da API (backend + worker no ar): não carrega
modelo nem repete regra, então triagem, fontes, verificação e avisos são os mesmos do app. A consulta de processo vai
direto ao DataJud (datajud.py).

    python -m mcp_lexai            # transporte stdio, o cliente MCP é quem inicia
Ambiente: LEXAI_API_URL (padrão http://127.0.0.1:8000) e LEXAI_MCP_ESPERA_S (padrão 600).

Sessão: perguntas e documentos exigem sessão na API (cada tarefa pertence à sessão que a criou). O servidor abre uma
na primeira chamada e a mantém entre as ferramentas, para `acompanhar_tarefa` enxergar a tarefa de `perguntar`:
  - LEXAI_EMAIL e LEXAI_SENHA: entra na conta;
  - ou LEXAI_ACEITAR_TERMOS=1: abre sessão de visitante aceitando a versão vigente dos termos (GET /auth/termos).
    Só defina se a pessoa leu e aceitou os termos; o MCP não aceita por ela.
Sem nenhum dos dois, as chamadas seguem sem sessão e a API responde 401 com a explicação.

Privacidade: o que uma ferramenta devolve vai para o modelo do cliente MCP, que pode rodar na nuvem. Por isso o
documento nunca é guardado (`guardar=false`) e o trecho literal do documento da pessoa não é devolvido.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import anyio
import httpx
from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel, Field

from . import datajud

API = os.getenv("LEXAI_API_URL", "http://127.0.0.1:8000").rstrip("/")
ESPERA_S = float(os.getenv("LEXAI_MCP_ESPERA_S", "600"))
LIMITE_BYTES = 20 * 2**20
OMITIDO = "(trecho do documento da pessoa omitido; confira no próprio documento)"
AVISO_FIXO = (
    "O Lexai explica o que o documento diz; não substitui advogado, Defensoria Pública ou o setor de atermação."
)
ETAPAS = {"na_fila": "Na fila", "lendo": "Lendo o documento", "classificando": "Identificando o documento",
          "buscando": "Buscando fontes", "escrevendo": "Escrevendo a explicação", "verificando": "Verificando as fontes"}

servidor = MCPServer(
    "lexai",
    log_level="WARNING",
    instructions=(
        "Lexai explica Direito do Trabalho brasileiro e documentos de processos trabalhistas, com fontes. Ao repassar "
        "uma resposta, mantenha a fonte de cada frase e os avisos, não acrescente conclusões próprias, não diga o que a "
        "pessoa deve fazer nem preveja resultado. As frases são geradas por IA e podem conter erros."
    ),
)


class Frase(BaseModel):
    texto: str
    fonte: str
    trecho: str = Field(description="trecho literal que sustenta a frase")


class Resultado(BaseModel):
    tarefa_id: str = Field(description="na análise de documento, é também o documento_id para perguntas")
    concluido: bool
    frases: list[Frase] = Field(default_factory=list)
    avisos: list[str] = Field(default_factory=list)
    erro: str | None = None
    observacao: str | None = None


COOKIE_SESSAO = "lexai_sessao"
_sessao: dict[str, str] = {}   # token da sessão aberta, reaproveitado entre as chamadas das ferramentas


def cliente_http() -> httpx.AsyncClient:
    # trust_env=False: um proxy do ambiente não pode ficar no caminho do documento da pessoa.
    cabecalhos = {"Authorization": f"Bearer {_sessao['token']}"} if _sessao.get("token") else None
    return httpx.AsyncClient(base_url=API, timeout=httpx.Timeout(30, read=None), trust_env=False, headers=cabecalhos)


async def _abrir_sessao(http: httpx.AsyncClient, renovar: bool = False) -> None:
    """Abre (ou renova) a sessão da API conforme o ambiente e passa a mandá-la como Bearer nesta e nas próximas chamadas."""
    if _sessao.get("token") and not renovar:
        return
    email, senha = os.getenv("LEXAI_EMAIL", ""), os.getenv("LEXAI_SENHA", "")
    if email and senha:
        r = await http.post("/auth/login", json={"email": email, "senha": senha})
    elif os.getenv("LEXAI_ACEITAR_TERMOS") == "1":
        termos = await http.get("/auth/termos")
        if termos.status_code == 404:   # API sem sessão de visitante (aceita chamada anônima): segue sem sessão
            return
        r = await http.post("/auth/visitante", json={"termos_versao": termos.json()["versao"]})
    else:
        return
    if r.is_error:
        raise ToolError(f"Não consegui abrir a sessão na API ({r.status_code}): {_detalhe(r)}")
    token = r.cookies.get(COOKIE_SESSAO) or r.json().get("access_token")
    if not token:
        raise ToolError("A API abriu a sessão, mas não devolveu o token.")
    _sessao["token"] = token
    http.headers["Authorization"] = f"Bearer {token}"


def _detalhe(r: httpx.Response) -> str:
    try:
        return r.json().get("detail", r.text)
    except ValueError:
        return r.text


def _sem_api() -> ToolError:
    return ToolError(f"Não consegui falar com a API do Lexai em {API}. Suba o Redis, o backend (`make backend`) e o "
                     "worker (`make worker`).")


async def _criar(http: httpx.AsyncClient, rota: str, **corpo) -> str:
    await _abrir_sessao(http)
    r = await http.post(rota, **corpo)
    if r.status_code == 401 and _sessao.get("token"):   # sessão expirou: renova uma vez e repete
        await _abrir_sessao(http, renovar=True)
        r = await http.post(rota, **corpo)
    if r.status_code == 401:
        raise ToolError(f"A API pede sessão ({_detalhe(r)}). Defina LEXAI_EMAIL e LEXAI_SENHA, ou LEXAI_ACEITAR_TERMOS=1 "
                        "depois de a pessoa ler e aceitar os termos (veja mcp_lexai/README.md).")
    if r.is_error:
        raise ToolError(f"A API recusou o pedido ({r.status_code}): {_detalhe(r)}")
    return r.json()["tarefa_id"]


def _aplicar(res: Resultado, evento: dict) -> None:
    tipo = evento["tipo"]
    if tipo == "frase":
        do_documento = evento["fonte"].lower().startswith("seu documento")
        res.frases.append(Frase(texto=evento["texto"], fonte=evento["fonte"],
                                trecho=OMITIDO if do_documento else evento["trecho_texto"]))
    elif tipo == "aviso":
        res.avisos.append(evento["texto"])
    elif tipo == "erro":
        res.erro, res.concluido = f"{evento['mensagem']} {evento['o_que_fazer']}", True
    elif tipo == "concluido":
        res.concluido = True


async def _acompanhar(http: httpx.AsyncClient, tarefa_id: str, ctx: Context) -> Resultado:
    res = Resultado(tarefa_id=tarefa_id, concluido=False)
    passos = 0
    with anyio.move_on_after(ESPERA_S):
        async with http.stream("GET", f"/tarefas/{tarefa_id}/eventos") as r:
            r.raise_for_status()
            async for linha in r.aiter_lines():
                if not linha.startswith("data:"):
                    continue
                evento = json.loads(linha[5:])
                if evento["tipo"] == "status":
                    passos += 1
                    await ctx.report_progress(passos, message=ETAPAS.get(evento["etapa"], evento["etapa"]))
                _aplicar(res, evento)
                if res.concluido:
                    break
    if not res.concluido:
        res.observacao = "A tarefa ainda não terminou. Chame acompanhar_tarefa com este tarefa_id."
    res.avisos.append(AVISO_FIXO)
    return res


@servidor.tool()
async def verificar_servico() -> dict[str, str]:
    """Diz se a API do Lexai, a fila (Redis) e o worker estão no ar."""
    try:
        async with cliente_http() as http:
            return (await http.get("/ready")).json()
    except (httpx.HTTPError, ValueError) as e:
        raise _sem_api() from e


@servidor.tool()
async def consultar_processo(numero: str, maximo_movimentos: int = 20) -> datajud.Processo:
    """Metadados públicos de um processo trabalhista no DataJud (CNJ): classe, órgão, assuntos e movimentos. Use só com
    o número que a própria pessoa informou. Não traz o teor de documentos nem nomes das partes."""
    try:
        return await datajud.consultar(numero, maximo_movimentos)
    except datajud.ConsultaRecusada as e:
        raise ToolError(str(e)) from e


@servidor.tool()
async def perguntar(pergunta: str, ctx: Context, documento_id: str | None = None) -> Resultado:
    """Pergunta sobre Direito do Trabalho brasileiro, respondida frase a frase com a fonte de cada uma. Com o
    documento_id devolvido por analisar_documento, responde também sobre aquele documento. Pode levar minutos."""
    if not pergunta.strip():
        raise ToolError("A pergunta está vazia.")
    try:
        async with cliente_http() as http:
            tarefa = await _criar(http, "/tarefas/perguntas", json={"pergunta": pergunta, "documento_id": documento_id})
            return await _acompanhar(http, tarefa, ctx)
    except httpx.HTTPError as e:
        raise _sem_api() from e


@servidor.tool()
async def analisar_documento(caminho: str, ctx: Context) -> Resultado:
    """Envia um documento de processo trabalhista (PDF, JPG, PNG ou WebP, até 20 MB; caminho absoluto nesta máquina)
    para o Lexai explicar. O arquivo não é guardado. Use só com arquivo que a pessoa pediu para analisar."""
    arquivo = Path(caminho).expanduser()
    if not arquivo.is_absolute() or not arquivo.is_file():
        raise ToolError("Informe o caminho absoluto de um arquivo que exista nesta máquina.")
    if arquivo.stat().st_size > LIMITE_BYTES:
        raise ToolError("Arquivo maior que 20 MB.")
    try:
        async with cliente_http() as http:
            # O nome do arquivo pode ter dado pessoal: vai um nome neutro (o backend confere o tipo pelo conteúdo).
            tarefa = await _criar(http, "/tarefas/documentos", files={"arquivo": ("documento", arquivo.read_bytes())},
                                  data={"guardar": "false"})
            return await _acompanhar(http, tarefa, ctx)
    except httpx.HTTPError as e:
        raise _sem_api() from e


@servidor.tool()
async def acompanhar_tarefa(tarefa_id: str, ctx: Context) -> Resultado:
    """Retoma uma tarefa que não terminou a tempo (o resultado fica disponível por cerca de uma hora)."""
    if not tarefa_id.isalnum():
        raise ToolError("tarefa_id inválido.")
    try:
        async with cliente_http() as http:
            await _abrir_sessao(http)
            return await _acompanhar(http, tarefa_id, ctx)
    except httpx.HTTPError as e:
        raise _sem_api() from e
