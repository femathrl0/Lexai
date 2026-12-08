"""API do Lexai (FastAPI): saúde, autenticação Argon2, envio com opt-in, SSE com reconexão, catálogos e LGPD.

Regra inegociável: nunca importa bibliotecas de ML (`tests/backend/test_sem_ml.py`).
"""
from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

from fastapi import Depends, FastAPI, Form, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
from redis import Redis
from redis.asyncio import Redis as AsyncRedis

from comum.catalogo import checklists_api, fases_api
from comum.log import configurar, registrador
from worker.filas import canal_tarefa

from . import auth, banco, filas, logs, privacidade
from .armazenamento import ArmazenamentoOriginais, ArquivoRecusado, extensao, guardar_entrada
from .config import config

log = registrador("backend")


@asynccontextmanager
async def ciclo(_app: FastAPI):
    configurar("backend")
    log.info("backend no ar", extra={"ambiente": config.lexai_ambiente, "minio": bool(config.minio_endpoint)})
    async def expurgar():
        while True:
            try:
                if config.database_url.strip():
                    await asyncio.to_thread(limpar_expiradas)
            except Exception as exc:
                log.error("falha na limpeza de sessões", extra={"erro": type(exc).__name__})
            await asyncio.sleep(30)

    tarefa = asyncio.create_task(expurgar())
    try:
        yield
    finally:
        tarefa.cancel()
        import contextlib

        with contextlib.suppress(asyncio.CancelledError):
            await tarefa


app = FastAPI(title="Lexai", version="0.2.0", lifespan=ciclo)


def origens_permitidas(valor: str) -> list[str]:
    return [origem.strip() for origem in valor.split(",") if origem.strip()]


ORIGENS = origens_permitidas(config.cors_origens)


@app.middleware("http")
async def proteger_cookie(request: Request, call_next):
    # Cookies de sessão só podem ser usados por formulários/fetch da mesma origem.
    if request.method in {"POST", "DELETE", "PUT", "PATCH"}:
        origem = request.headers.get("origin")
        permitidas = {str(request.base_url).rstrip("/"), *ORIGENS}
        if request.headers.get("sec-fetch-site") == "cross-site" or (origem and origem not in permitidas):
            return JSONResponse({"detail": "Origem não permitida."}, status_code=403)
    resposta = await call_next(request)
    resposta.headers["Cache-Control"] = "no-store"
    return resposta


if ORIGENS:
    app.add_middleware(CORSMiddleware, allow_origins=ORIGENS, allow_credentials=True,
                       expose_headers=["X-Lexai-Sessao"],
                       allow_methods=["GET", "POST", "DELETE"], allow_headers=["*"])

AVISO_FIXO = (
    "O Lexai explica o que o documento diz; não substitui advogado, Defensoria Pública, sindicato ou o setor de atermação."
)

COOKIE_SESSAO = "lexai_sessao"


def get_redis() -> Redis:
    return Redis.from_url(config.redis_url)


def _conectar_db():
    url = config.database_url.strip().replace("postgresql+psycopg://", "postgresql://", 1)
    if not url:
        return None
    import psycopg

    return psycopg.connect(url, autocommit=True)


def _armazenamento() -> ArmazenamentoOriginais | None:
    if not config.minio_endpoint or not config.minio_access_key or not config.minio_secret_key:
        return None
    return ArmazenamentoOriginais(
        endpoint=config.minio_endpoint,
        access_key=config.minio_access_key,
        secret_key=config.minio_secret_key,
        bucket=config.minio_bucket,
        secure=config.minio_seguro,
        chave_cripto=config.minio_chave_cripto,
    )


def limpar_expiradas():
    with _conectar_db() as conn:
        with conn.transaction():
            conn.execute("SELECT id FROM sessoes WHERE expira_em <= now() ORDER BY id FOR UPDATE")
            privacidade.limpar_tarefas(conn)
            conn.execute("DELETE FROM sessoes WHERE expira_em <= now()")
        privacidade.processar_pendencias(conn, get_redis(), _armazenamento)


def sessao_expirada():
    return HTTPException(status_code=401, detail="Sessão inválida ou expirada.", headers={"X-Lexai-Sessao": "expirada"})


def usuario_atual(request: Request, authorization: str | None = Header(default=None)) -> str:
    token = auth.extrair_bearer(authorization) or request.cookies.get(COOKIE_SESSAO)
    if not config.database_url.strip():
        raise HTTPException(status_code=503, detail="Banco de dados não configurado para sessões.")
    if not token:
        raise HTTPException(status_code=401, detail="Inicie uma sessão após ler o aviso de privacidade.")
    with _conectar_db() as conn:
        conta_id = banco.validar_sessao(conn, token)
    if not conta_id:
        raise sessao_expirada()
    request.state.sessao_id = token
    return conta_id


class Credenciais(BaseModel):
    email: str
    senha: str


class Cadastro(Credenciais):
    termos_versao: str | None = None


class Aceite(BaseModel):
    termos_versao: str


def exigir_aceite(versao):
    if versao != banco.TERMOS_VERSAO:
        raise HTTPException(status_code=400, detail="Leia e aceite a versão atual dos termos de uso e privacidade.")


def abrir_sessao(conn, response, conta_id):
    token, expira = banco.criar_sessao(conn, conta_id, minutos=config.sessao_minutos)
    response.set_cookie(COOKIE_SESSAO, token, httponly=True, secure=config.producao,
                        samesite="strict", max_age=config.sessao_minutos * 60)
    return {"conta_id": conta_id, "expira_em": expira.isoformat()}


def exigir_conta_com_termos(conn, usuario):
    if usuario.startswith("visitante:") or usuario == "anonimo":
        raise HTTPException(status_code=401, detail="Entre na sua conta para usar este recurso.")
    row = conn.execute("SELECT termos_versao FROM contas WHERE id = %s::uuid", (usuario,)).fetchone()
    if not row or row[0] != banco.TERMOS_VERSAO:
        raise HTTPException(status_code=403, detail="Aceite os termos atuais antes de guardar documentos.")


@app.get("/auth/termos")
def termos():
    return {"versao": banco.TERMOS_VERSAO,
            "texto": "O Lexai explica documentos e não substitui orientação jurídica. "
            "Documentos, trechos e respostas sem opção de guarda são apagados ao sair ou expirar a sessão. "
            "Guardar exige conta e aceite: apenas o original guardado é cifrado, por até "
            f"{config.retencao_dias} dias. Você pode apagar sua conta e seus dados no perfil. "
            "Não envie dados pessoais desnecessários ou documentos de terceiros sem autorização."}


@app.post("/auth/visitante")
def visitante(aceite: Aceite, response: Response, request: Request, redis: Redis = Depends(get_redis)):
    exigir_aceite(aceite.termos_versao)
    auth.limitar_tentativas(redis, f"visitante:{request.client.host}", limite=config.max_visitantes_ip, janela=60)
    if not config.database_url.strip():
        raise HTTPException(status_code=503, detail="Banco de dados não configurado para sessões.")
    with _conectar_db() as conn:
        return abrir_sessao(conn, response, None)


@app.post("/auth/termos")
def aceitar_termos(aceite: Aceite, usuario: str = Depends(usuario_atual)):
    exigir_aceite(aceite.termos_versao)
    if usuario.startswith("visitante:"):
        raise HTTPException(status_code=401, detail="Entre na sua conta.")
    with _conectar_db() as conn:
        conn.execute("UPDATE contas SET termos_versao = %s, termos_aceitos_em = now() WHERE id = %s::uuid",
                     (banco.TERMOS_VERSAO, usuario))
    return {"ok": True}


class Pergunta(BaseModel):
    pergunta: str
    documento_id: str | None = None


class TarefaCriada(BaseModel):
    tarefa_id: str
    aviso: str = AVISO_FIXO


@app.get("/health")
def health() -> dict:
    """Liveness: o processo responde (o orquestrador de contêineres reinicia se falhar)."""
    return {"status": "ok"}


@app.get("/ready")
def ready(redis: Redis = Depends(get_redis)) -> JSONResponse:
    """Readiness: Redis (fila) e Postgres respondem e há worker vivo. 503 tira o backend do balanceamento."""
    checagens: dict[str, str] = {}
    try:
        redis.ping()
        checagens["redis"] = "ok"
        from rq import Worker

        checagens["workers"] = str(len(Worker.all(connection=redis)))
    except Exception as e:  # noqa: BLE001
        checagens["redis"] = f"falha: {type(e).__name__}"
    if config.database_url:
        try:
            from sqlalchemy import create_engine, text

            with create_engine(config.database_url, pool_pre_ping=True).connect() as c:
                c.execute(text("select 1"))
            checagens["postgres"] = "ok"
        except Exception as e:  # noqa: BLE001
            checagens["postgres"] = f"falha: {type(e).__name__}"
    pronto = all(v == "ok" for k, v in checagens.items() if k != "workers")
    return JSONResponse({"status": "pronto" if pronto else "indisponivel", **checagens}, status_code=200 if pronto else 503)


@app.post("/auth/registrar")
def registrar(cred: Cadastro, response: Response, request: Request, redis: Redis = Depends(get_redis)) -> dict:
    exigir_aceite(cred.termos_versao)
    auth.limitar_tentativas(redis, f"cadastro:{request.client.host}", limite=config.max_cadastros_ip, janela=60)
    if not config.database_url.strip():
        raise HTTPException(status_code=503, detail="Banco de dados não configurado para contas.")
    from psycopg.errors import UniqueViolation

    with _conectar_db() as conn, conn.transaction():
        try:
            conta_id = banco.criar_conta(conn, cred.email, cred.senha)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except UniqueViolation:
            raise HTTPException(status_code=409, detail="Conta já cadastrada.") from None
        sessao = abrir_sessao(conn, response, conta_id)
    logs.registrar_evento("conta_criada", conta_id=conta_id)
    return sessao


@app.post("/auth/login")
def login(cred: Cadastro, response: Response, request: Request, redis: Redis = Depends(get_redis)) -> dict:
    if not config.database_url.strip():
        raise HTTPException(status_code=503, detail="Banco de dados não configurado para contas.")
    ip = f"login:ip:{request.client.host}"
    email = f"login:email:{cred.email.strip().lower()}"
    auth.verificar_limite(redis, ip, config.max_falhas_ip)
    auth.verificar_limite(redis, email, config.max_tentativas_login)
    with _conectar_db() as conn:
        conta_id = banco.autenticar_conta(conn, cred.email, cred.senha)
        if not conta_id:
            auth.limitar_tentativas(redis, ip, limite=config.max_falhas_ip)
            auth.limitar_tentativas(redis, email, limite=config.max_tentativas_login)
            raise HTTPException(status_code=401, detail="E-mail ou senha inválidos.")
        redis.delete(auth.chave_limite(email))
        row = conn.execute("SELECT termos_versao FROM contas WHERE id = %s::uuid", (conta_id,)).fetchone()
        if not row or row[0] != banco.TERMOS_VERSAO:
            exigir_aceite(cred.termos_versao)
            conn.execute("UPDATE contas SET termos_versao = %s, termos_aceitos_em = now() WHERE id = %s::uuid",
                         (banco.TERMOS_VERSAO, conta_id))
        sessao = abrir_sessao(conn, response, conta_id)
    logs.registrar_evento("login_sucesso", conta_id=conta_id)
    return sessao


@app.post("/auth/logout")
def logout(request: Request, response: Response, redis: Redis = Depends(get_redis),
           authorization: str | None = Header(default=None)) -> dict:
    token = auth.extrair_bearer(authorization) or request.cookies.get(COOKIE_SESSAO)
    if config.database_url.strip() and token and banco._token_valido(token):
        with _conectar_db() as conn:
            with conn.transaction():
                conn.execute("SELECT id FROM sessoes WHERE id = %s::uuid FOR UPDATE", (token,))
                ids = privacidade.limpar_tarefas(conn, sessao_id=token)
                banco.revogar_sessao(conn, token)
            privacidade.processar_pendencias(conn, redis, _armazenamento, ids)
    response.delete_cookie(COOKIE_SESSAO)
    return {"ok": True}


@app.delete("/conta/meus-dados")
@app.delete("/eu")
def apagar_meus_dados(response: Response, usuario: str = Depends(usuario_atual), redis: Redis = Depends(get_redis)) -> dict:
    if usuario == "anonimo" or usuario.startswith("visitante:"):
        raise HTTPException(status_code=401, detail="Autentique-se para apagar seus dados.")
    if not config.database_url.strip():
        raise HTTPException(status_code=503, detail="Banco de dados não configurado.")
    with _conectar_db() as conn:
        with conn.transaction():
            conn.execute("SELECT id FROM contas WHERE id = %s::uuid FOR UPDATE", (usuario,))
            conn.execute("SELECT id FROM sessoes WHERE conta_id = %s::uuid ORDER BY id FOR UPDATE", (usuario,))
            ids = privacidade.limpar_tarefas(conn, conta_id=usuario)
            resumo = banco.apagar_dados_usuario(conn, usuario)
        resumo.update(privacidade.processar_pendencias(conn, redis, _armazenamento, ids))
    if resumo["limpeza_pendente"]:
        response.status_code = 202
    response.delete_cookie(COOKIE_SESSAO)
    logs.registrar_evento("dados_apagados", conta_id=usuario, **resumo)
    return {"ok": True, **resumo}


@app.get("/catalogo/fases")
def listar_fases() -> dict:
    return fases_api()


@app.get("/catalogo/checklists")
def listar_checklists() -> dict:
    return checklists_api()


@app.post("/tarefas/documentos", response_model=TarefaCriada)
async def enviar_documento(
    request: Request,
    arquivo: UploadFile,
    guardar: bool = Form(False),
    redis: Redis = Depends(get_redis),
    usuario: str = Depends(usuario_atual),
) -> TarefaCriada:
    arm = None
    if guardar:
        with _conectar_db() as conn:
            exigir_conta_com_termos(conn, usuario)
        arm = _armazenamento()
        if arm is None:
            raise HTTPException(status_code=503, detail="Guarda indisponível. Envie sem marcar guardar.")
    # Tamanho e tipo pelo conteúdo; o nome que a pessoa deu ao arquivo não vai para o disco nem para o MinIO.
    # Sem opt-in a cópia de entrada é apagada pelo worker depois da análise (RNF01).
    dados = await arquivo.read(config.upload_max_mb * 2**20 + 1)
    try:
        referencia = guardar_entrada(dados)
    except ArquivoRecusado as e:
        raise HTTPException(status_code=413 if "maior" in str(e) else 415, detail=str(e)) from e
    tarefa_id = uuid.uuid4().hex
    original_chave = None
    prazo = datetime.now(UTC) + timedelta(days=config.retencao_dias) if guardar else None
    try:
        with _conectar_db() as conn, conn.transaction():
            expira = preparar_tarefa(conn, request, usuario)
            if arm is not None:
                original_chave = arm.guardar_dados(usuario, tarefa_id, dados, extensao(dados))
            banco.registrar_tarefa_e_consentimento(
                conn,
                tarefa_id=tarefa_id,
                conta_id=usuario,
                fila="documentos",
                guardar=guardar,
                prazo_exclusao=prazo,
                original_chave=original_chave,
                sessao_id=request.state.sessao_id,
                expira_em=prazo or expira,
                entrada_ref=referencia,
            )
    except Exception:
        privacidade.apagar_entrada(referencia)
        if original_chave:
            arm.cliente.remove_object(arm.bucket, original_chave)
        raise
    marcar_prazo(redis, tarefa_id, prazo or prazo_request(request))
    filas.enfileirar_documento(redis, usuario, referencia, False, tarefa_id=tarefa_id)
    remover_enfileiramento_revogado(redis, tarefa_id)

    logs.registrar_evento("documento_enfileirado", tarefa_id=tarefa_id, guardar=guardar)
    return TarefaCriada(tarefa_id=tarefa_id)


@app.post("/tarefas/perguntas", response_model=TarefaCriada)
def enviar_pergunta(
    request: Request,
    corpo: Pergunta,
    redis: Redis = Depends(get_redis),
    usuario: str = Depends(usuario_atual),
) -> TarefaCriada:
    tarefa_id = uuid.uuid4().hex
    with _conectar_db() as conn, conn.transaction():
        if corpo.documento_id and not banco.verificar_dono_tarefa(conn, corpo.documento_id, usuario):
            raise HTTPException(status_code=403, detail="Sem permissão para perguntar sobre este documento.")
        expira = preparar_tarefa(conn, request, usuario)
        banco.registrar_tarefa_e_consentimento(
            conn,
            tarefa_id=tarefa_id,
            conta_id=usuario,
            fila="perguntas",
            guardar=False,
            sessao_id=request.state.sessao_id,
            expira_em=expira,
        )
    marcar_prazo(redis, tarefa_id, prazo_request(request))
    filas.enfileirar_pergunta(redis, usuario, corpo.pergunta, corpo.documento_id, tarefa_id=tarefa_id)
    remover_enfileiramento_revogado(redis, tarefa_id)
    logs.registrar_evento("pergunta_enfileirada", tarefa_id=tarefa_id)
    return TarefaCriada(tarefa_id=tarefa_id)


def preparar_tarefa(conn, request, usuario):
    # Mesma ordem de travas da exclusão da conta: conta -> sessão -> tarefas.
    if not usuario.startswith("visitante:"):
        row = conn.execute("SELECT id FROM contas WHERE id = %s::uuid FOR KEY SHARE", (usuario,)).fetchone()
        if not row:
            raise HTTPException(status_code=401, detail="Conta encerrada durante o envio.")
    return expira_sessao(conn, request)


def expira_sessao(conn, request):
    row = conn.execute("SELECT expira_em FROM sessoes WHERE id = %s::uuid AND expira_em > now() FOR KEY SHARE",
                       (request.state.sessao_id,)).fetchone()
    if not row:
        raise sessao_expirada()
    expira = row[0]
    request.state.expira_em = expira
    return expira


def prazo_request(request):
    return request.state.expira_em


def marcar_prazo(redis, tarefa_id, expira):
    redis.set(f"privacidade:{tarefa_id}", str(int(expira.timestamp())),
              ex=max(1, int((expira - datetime.now(UTC)).total_seconds())) + 86400)


def remover_enfileiramento_revogado(redis, tarefa_id):
    if redis.exists(f"apagada:{tarefa_id}"):
        privacidade.remover_job(redis, tarefa_id)
        raise HTTPException(status_code=401, detail="Sessão encerrada durante o envio.")


def consultar(funcao, *args):
    with _conectar_db() as conn:
        return funcao(conn, *args)


def estado_stream(conn, token, tarefa_id, usuario):
    if not banco.validar_sessao(conn, token):
        return "expirada"
    return "ativa" if banco.verificar_dono_tarefa(conn, tarefa_id, usuario) else "encerrada"


@app.get("/tarefas/{tarefa_id}/eventos")
async def eventos(
    tarefa_id: str,
    request: Request,
    desde: int | None = Query(default=None, ge=-1, description="último id SSE recebido"),
    ultimo_ordem: int | None = Query(default=None, ge=-1, description="alias antigo de desde"),
    last_event_id: str | None = Header(default=None),
    usuario: str = Depends(usuario_atual),
) -> StreamingResponse:
    """Reenvia do banco os eventos depois de `ultimo_ordem` (reconexão) e segue pelo pub/sub da tarefa.

    Inscreve no canal **antes** de ler o banco: um evento publicado entre a leitura e a inscrição chegaria por nenhum
    dos dois. O que vier pelos dois caminhos é descartado pelo `seq` (no banco, `resultados.ordem`).
    """
    cursores = [n for n in (desde, ultimo_ordem) if n is not None]
    if last_event_id is not None:
        try:
            cursor = int(last_event_id)
            if cursor < -1:
                raise ValueError
        except ValueError:
            raise HTTPException(status_code=400, detail="Last-Event-ID deve ser um número de sequência válido.") from None
        cursores.append(cursor)
    ultima_recebida = max(cursores, default=-1)
    if config.database_url.strip():
        if not await asyncio.to_thread(consultar, banco.verificar_dono_tarefa, tarefa_id, usuario):
            raise HTTPException(status_code=403, detail="Sem permissão para acompanhar esta tarefa.")

    redis = AsyncRedis.from_url(config.redis_url)
    pubsub = redis.pubsub()
    try:
        await pubsub.subscribe(canal_tarefa(tarefa_id))
    except Exception:
        await pubsub.aclose()
        await redis.aclose()
        raise

    async def fluxo() -> AsyncIterator[str]:
        enviado = ultima_recebida
        try:
            if config.database_url.strip():
                pendentes = await asyncio.to_thread(consultar, banco.ler_resultados_desde, tarefa_id, ultima_recebida)
                for item in pendentes:
                    seq = int(item.pop("_ordem_banco"))
                    enviado = max(enviado, seq)
                    yield f"id: {seq}\ndata: {json.dumps({'seq': seq, **item}, ensure_ascii=False, separators=(',', ':'))}\n\n"
                    if item.get("tipo") in ("concluido", "erro"):
                        return
            while not await request.is_disconnected():
                msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                estado = await asyncio.to_thread(consultar, estado_stream, request.state.sessao_id, tarefa_id, usuario)
                if estado == "expirada":
                    yield 'event: sessao_expirada\ndata: {}\n\n'
                    break
                if estado == "encerrada":
                    yield 'data: {"tipo":"erro","mensagem":"Tarefa encerrada.","o_que_fazer":"Inicie outra análise."}\n\n'
                    break
                if msg is None:
                    await asyncio.sleep(0.05)
                    continue
                dado = msg["data"].decode()
                evento = json.loads(dado)
                seq = evento.get("seq", 0)
                if seq <= enviado:
                    continue  # já saiu do banco
                enviado = max(enviado, seq)
                yield f"id: {seq}\ndata: {dado}\n\n"
                if evento.get("tipo") in ("concluido", "erro"):
                    break
        finally:
            await pubsub.unsubscribe()
            await pubsub.aclose()
            await redis.aclose()

    return StreamingResponse(fluxo(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})
