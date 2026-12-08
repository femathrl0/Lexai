"""Fluxos reais de #92/#93. Use LEXAI_TEST_DATABASE_URL com um Postgres descartável.

Cada teste cria seu próprio schema; a migração 0003 roda sobre as tabelas de autenticação da 0001.
Não exige pgvector, porque não executa inferência nem altera os índices jurídicos.
"""
import importlib.util
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import fakeredis
import psycopg
import pytest
from fastapi.testclient import TestClient

from backend import banco, main

pytestmark = pytest.mark.integracao


@pytest.fixture
def ambiente(monkeypatch):
    url = os.getenv("LEXAI_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Defina LEXAI_TEST_DATABASE_URL para executar com PostgreSQL.")
    schema = "teste_privacidade_" + uuid.uuid4().hex
    admin = psycopg.connect(url, autocommit=True)
    admin.execute(f"CREATE SCHEMA {schema}")

    def conectar():
        return psycopg.connect(url, options=f"-c search_path={schema}", autocommit=True)

    conn = conectar()
    raiz = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("inicial", raiz / "infra/migracoes/versions/0001_esquema_inicial.py")
    inicial = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(inicial)
    sqls = []
    monkeypatch.setattr(inicial.op, "execute", sqls.append)
    inicial.upgrade()
    # DDL original de contas até resultados, sem os índices de ML que não pertencem a este teste.
    ddl = sqls[-1].split("CREATE TABLE corpus_juridico")[0]
    conn.execute(ddl)
    conn.execute("""CREATE TABLE trechos_usuario (
        id text, conta_id uuid REFERENCES contas(id) ON DELETE CASCADE,
        tarefa_id text REFERENCES tarefas(id) ON DELETE CASCADE,
        parte text, texto text, posicao jsonb, expira_em timestamptz)""")
    spec = importlib.util.spec_from_file_location("privacidade", raiz / "infra/migracoes/versions/0003_privacidade_sessoes.py")
    migracao = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migracao)
    monkeypatch.setattr(migracao.op, "execute", conn.execute)
    migracao.upgrade()
    redis = fakeredis.FakeRedis()
    anteriores = main.app.dependency_overrides.copy()
    main.app.dependency_overrides.clear()
    main.app.dependency_overrides[main.get_redis] = lambda: redis
    monkeypatch.setattr(main, "get_redis", lambda: redis)
    monkeypatch.setattr(main, "_conectar_db", conectar)
    monkeypatch.setattr(main.config, "database_url", url)
    monkeypatch.setattr(main.config, "minio_endpoint", "")
    try:
        yield TestClient(main.app), redis, conn, conectar
    finally:
        main.app.dependency_overrides.clear()
        main.app.dependency_overrides.update(anteriores)
        conn.close()
        admin.execute(f"DROP SCHEMA {schema} CASCADE")
        admin.close()


def cadastrar(cliente, email="ana@exemplo.com"):
    return cliente.post("/auth/registrar", json={"email": email, "senha": "senha-segura123",
                                              "termos_versao": banco.TERMOS_VERSAO})


def perguntar(cliente):
    r = cliente.post("/tarefas/perguntas", json={"pergunta": "O que é FGTS?"})
    assert r.status_code == 200, r.text
    return r.json()["tarefa_id"]


def test_cookie_aceite_conta_antiga_e_expiracao(ambiente):
    c, _, db, _ = ambiente
    r = cadastrar(c)
    assert r.status_code == 200, r.text
    assert "access_token" not in r.json()
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert db.execute("SELECT termos_versao, termos_aceitos_em FROM contas").fetchone()[0] == banco.TERMOS_VERSAO
    db.execute("UPDATE contas SET termos_versao = NULL, termos_aceitos_em = NULL")
    c.post("/auth/logout")
    dados = {"email": "ana@exemplo.com", "senha": "senha-segura123"}
    assert c.post("/auth/login", json=dados).status_code == 400
    assert c.post("/auth/login", json={**dados, "termos_versao": banco.TERMOS_VERSAO}).status_code == 200
    db.execute("UPDATE sessoes SET expira_em = now() - interval '1 second'")
    assert c.post("/tarefas/perguntas", json={"pergunta": "FGTS?"}).status_code == 401


def test_visitantes_isolados_e_sem_guarda(ambiente):
    c, _, _, _ = ambiente
    dados = {"termos_versao": banco.TERMOS_VERSAO}
    assert c.post("/auth/visitante", json=dados).status_code == 200
    primeira = c.cookies.get(main.COOKIE_SESSAO)
    tarefa = perguntar(c)
    c.cookies.clear()
    assert c.post("/auth/visitante", json=dados).status_code == 200
    assert c.get(f"/tarefas/{tarefa}/eventos").status_code == 403
    assert c.post("/tarefas/perguntas", json={"pergunta": "Resultado?", "documento_id": tarefa}).status_code == 403
    assert c.post("/tarefas/documentos", data={"guardar": "true"},
                  files={"arquivo": ("s.pdf", b"%PDF-1.4")}).status_code == 401
    # Substitui a sessão inteira: o cookie recebido tem domínio e não é
    # sobrescrito por um cookie sem domínio nas versões atuais do cliente.
    c.cookies.clear()
    c.cookies.set(main.COOKIE_SESSAO, primeira)
    assert c.post("/tarefas/perguntas", json={"pergunta": "Resultado?", "documento_id": tarefa}).status_code == 200


def test_logout_apaga_resultado_cache_fila_e_entrada(ambiente, tmp_path, monkeypatch):
    c, r, db, _ = ambiente
    assert cadastrar(c).status_code == 200
    arquivo = tmp_path / "entrada.pdf"
    arquivo.write_bytes(b"%PDF-1.4")
    monkeypatch.setattr(main, "guardar_entrada", lambda dados: str(arquivo))
    resposta = c.post("/tarefas/documentos", files={"arquivo": ("s.pdf", b"%PDF-1.4")})
    assert resposta.status_code == 200, resposta.text
    tarefa = resposta.json()["tarefa_id"]
    dono = db.execute("SELECT conta_id::text FROM tarefas WHERE id = %s", (tarefa,)).fetchone()[0]
    db.execute("INSERT INTO resultados (tarefa_id, ordem, evento) VALUES (%s, 1, '{}'::jsonb)", (tarefa,))
    r.set(f"trechos_usuario:{dono}:{tarefa}", "segredo")
    assert c.post("/auth/logout").status_code == 200
    assert db.execute("SELECT count(*) FROM tarefas").fetchone()[0] == 0
    assert db.execute("SELECT count(*) FROM resultados").fetchone()[0] == 0
    assert not r.exists(f"trechos_usuario:{dono}:{tarefa}", f"rq:job:{tarefa}")
    assert not arquivo.exists()
    assert db.execute("SELECT count(*) FROM contas").fetchone()[0] == 1


def test_expurgo_e_worker_nao_ressuscita_resultado(ambiente):
    from contratos import Status
    from worker.publicacao import GravadorPostgres

    c, _, db, conectar = ambiente
    cadastrar(c)
    tarefa = perguntar(c)
    db.execute("UPDATE tarefas SET expira_em = now() - interval '1 second'")
    main.limpar_expiradas()
    gravador = GravadorPostgres("nao-usada")
    gravador._conexao = conectar()
    try:
        gravador(tarefa, 1, Status(etapa="lendo"), "documentos")
        assert db.execute("SELECT count(*) FROM tarefas").fetchone()[0] == 0
        assert db.execute("SELECT count(*) FROM resultados").fetchone()[0] == 0
    finally:
        gravador._conexao.close()


def test_guarda_desligada_nao_registra_consentimento_e_exclusao_total(ambiente):
    c, r, db, _ = ambiente
    cadastrar(c)
    tarefa = perguntar(c)
    dono = db.execute("SELECT conta_id::text FROM tarefas WHERE id = %s", (tarefa,)).fetchone()[0]
    assert c.post("/tarefas/documentos", data={"guardar": "true"},
                  files={"arquivo": ("s.pdf", b"%PDF-1.4")}).status_code == 503
    assert db.execute("SELECT count(*) FROM consentimentos").fetchone()[0] == 0
    r.set(f"trechos_usuario:{dono}:{tarefa}", "segredo")
    assert c.delete("/eu").status_code == 200
    for tabela in ("contas", "sessoes", "tarefas", "resultados", "consentimentos"):
        assert db.execute(f"SELECT count(*) FROM {tabela}").fetchone()[0] == 0
    assert not r.exists(f"trechos_usuario:{dono}:{tarefa}", f"rq:job:{tarefa}")


def test_so_duplicidade_retorna_conta_ja_cadastrada(ambiente, monkeypatch):
    c, _, _, _ = ambiente
    assert cadastrar(c).status_code == 200
    assert cadastrar(c).status_code == 409
    def falhar(*args):
        raise OSError("banco indisponível")
    monkeypatch.setattr(banco, "criar_conta", falhar)
    with pytest.raises(OSError):
        cadastrar(c, "outra@exemplo.com")


@pytest.mark.parametrize("motivo", ["conta", "prazo"])
def test_logout_preserva_documento_guardado_e_exclusao_remove_original(ambiente, monkeypatch, tmp_path, motivo):
    from backend.armazenamento import ArmazenamentoOriginais

    class Minio:
        def __init__(self):
            self.objetos = {}

        def put_object(self, bucket, chave, dados, **kwargs):
            self.objetos[chave] = dados.read()

        def remove_object(self, bucket, chave):
            self.objetos.pop(chave, None)

        def list_objects(self, bucket, prefix, recursive):
            return [SimpleNamespace(object_name=k) for k in self.objetos if k.startswith(prefix)]

    c, r, db, _ = ambiente
    cadastrar(c)
    minio = Minio()
    arm = ArmazenamentoOriginais(endpoint="teste", access_key="a", secret_key="b", chave_cripto="teste", cliente=minio)
    monkeypatch.setattr(main, "_armazenamento", lambda: arm)
    entrada = tmp_path / "upload.pdf"
    entrada.write_bytes(b"%PDF-1.4")
    monkeypatch.setattr(main, "guardar_entrada", lambda dados: str(entrada))
    resposta = c.post("/tarefas/documentos", data={"guardar": "true"},
                      files={"arquivo": ("s.pdf", b"%PDF-1.4")})
    assert resposta.status_code == 200, resposta.text
    tarefa = resposta.json()["tarefa_id"]
    assert db.execute("SELECT guardar FROM consentimentos").fetchone()[0] is True
    assert next(iter(minio.objetos.values())) != b"%PDF-1.4"
    # A entrada transitória sempre é descartada; só a cópia cifrada é preservada.
    from rq.job import Job
    assert Job.fetch(tarefa, connection=r).kwargs["guardar"] is False
    c.post("/auth/logout")
    assert db.execute("SELECT count(*) FROM tarefas").fetchone()[0] == 1
    assert minio.objetos
    if motivo == "prazo":
        main.limpar_expiradas()
        assert minio.objetos
        assert db.execute("SELECT t.expira_em = c.prazo_exclusao FROM tarefas t "
                          "JOIN consentimentos c ON c.tarefa_id = t.id").fetchone() == (True,)
        db.execute("UPDATE tarefas SET expira_em = now() - interval '1 second' WHERE id = %s", (tarefa,))
        main.limpar_expiradas()
        assert not minio.objetos and not entrada.exists()
        assert not r.exists(f"rq:job:{tarefa}")
        assert db.execute("SELECT count(*) FROM tarefas").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM consentimentos").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM contas").fetchone() == (1,)
        return
    c.post("/auth/login", json={"email": "ana@exemplo.com", "senha": "senha-segura123"})
    assert c.delete("/eu").json()["originais_removidos"] == 1
    assert not minio.objetos


def test_duas_contas_simultaneas_isolam_trechos_chat_replay_e_exclusao(ambiente, monkeypatch):
    from fakeredis.aioredis import FakeRedis

    ana, _, db, _ = ambiente
    bia = TestClient(main.app)
    clientes = [ana, bia]
    donos = [cadastrar(c, email).json()["conta_id"]
             for c, email in zip(clientes, ["ana@exemplo.com", "bia@exemplo.com"], strict=True)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        tarefas = list(pool.map(perguntar, clientes))
    monkeypatch.setattr(main, "AsyncRedis", SimpleNamespace(from_url=lambda url: FakeRedis()))
    for i, tarefa in enumerate(tarefas):
        db.execute("INSERT INTO trechos_usuario (id, conta_id, tarefa_id, texto) VALUES (%s, %s, %s, %s)",
                   (str(i), donos[i], tarefa, f"restrito-{i}"))
        db.execute("INSERT INTO resultados (tarefa_id, ordem, evento) VALUES (%s, 1, %s::jsonb)",
                   (tarefa, '{"tipo":"concluido","versoes":{}}'))
    for i, cliente in enumerate(clientes):
        outra = tarefas[1 - i]
        assert cliente.get(f"/tarefas/{outra}/eventos").status_code == 403
        assert cliente.post("/tarefas/perguntas", json={"pergunta": "Resumo?", "documento_id": outra}).status_code == 403
        assert not banco.ler_trechos_usuario(db, donos[i], tarefa_id=outra)
        assert [t["texto"] for t in banco.ler_trechos_usuario(db, donos[i])] == [f"restrito-{i}"]
    assert ana.delete("/eu").status_code == 200
    assert db.execute("SELECT texto FROM trechos_usuario").fetchall() == [("restrito-1",)]
    assert '"tipo":"concluido"' in bia.get(f"/tarefas/{tarefas[1]}/eventos").text


def test_logout_limpa_somente_os_temporarios_da_sessao_atual(ambiente):
    c, _, db, _ = ambiente
    cadastrar(c)
    primeira = c.cookies.get(main.COOKIE_SESSAO)
    tarefa1 = perguntar(c)
    c.post("/auth/login", json={"email": "ana@exemplo.com", "senha": "senha-segura123"})
    tarefa2 = perguntar(c)
    c.post("/auth/logout")
    assert db.execute("SELECT id FROM tarefas").fetchall() == [(tarefa1,)]
    c.cookies.set(main.COOKIE_SESSAO, primeira)
    assert c.post("/tarefas/perguntas", json={"pergunta": "Outra?", "documento_id": tarefa1}).status_code == 200
    assert c.get(f"/tarefas/{tarefa2}/eventos").status_code == 403


def test_dono_recebe_replay_sse(ambiente, monkeypatch):
    from fakeredis.aioredis import FakeRedis

    c, _, db, _ = ambiente
    cadastrar(c)
    tarefa = perguntar(c)
    db.execute("INSERT INTO resultados (tarefa_id, ordem, evento) VALUES (%s, 1, %s::jsonb)",
               (tarefa, '{"tipo":"concluido","versoes":{}}'))
    monkeypatch.setattr(main, "AsyncRedis", SimpleNamespace(from_url=lambda url: FakeRedis()))
    resposta = c.get(f"/tarefas/{tarefa}/eventos")
    assert resposta.status_code == 200
    assert '"seq":1' in resposta.text and '"tipo":"concluido"' in resposta.text
