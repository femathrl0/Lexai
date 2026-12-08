"""Replay, reconexão e a corrida banco/pubsub da issue #87, com PostgreSQL real e fakeredis."""
import asyncio
import json
from types import SimpleNamespace

import fakeredis
import pytest
from fakeredis.aioredis import FakeRedis as AsyncFakeRedis

from backend import banco, main
from contratos import Concluido, Status, Versoes
from tests.backend.test_privacidade_postgres import ambiente as ambiente
from tests.backend.test_privacidade_postgres import cadastrar, perguntar
from worker.publicacao import GravadorPostgres, publicar

pytestmark = pytest.mark.integracao


def ids(resposta):
    return [int(linha[4:]) for linha in resposta.text.splitlines() if linha.startswith("id: ")]


@pytest.mark.parametrize("query,cabecalho,esperado", [
    ("desde=1", {}, [2, 3]), ("", {"Last-Event-ID": "1"}, [2, 3]),
    ("ultimo_ordem=1", {}, [2, 3]), ("desde=0", {"Last-Event-ID": "2"}, [3]),
])
def test_cursor_ordena_replay_e_emite_ids(ambiente, monkeypatch, query, cabecalho, esperado):
    c, _, db, _ = ambiente
    cadastrar(c)
    tarefa = perguntar(c)
    for ordem, tipo in [(2, "status"), (1, "status"), (3, "concluido")]:
        db.execute("INSERT INTO resultados (tarefa_id, ordem, evento) VALUES (%s, %s, %s::jsonb)",
                   (tarefa, ordem, json.dumps({"tipo": tipo})))
    monkeypatch.setattr(main, "AsyncRedis", SimpleNamespace(from_url=lambda url: AsyncFakeRedis()))
    resposta = c.get(f"/tarefas/{tarefa}/eventos?{query}", headers=cabecalho)
    assert resposta.status_code == 200
    assert ids(resposta) == esperado
    assert resposta.headers["x-accel-buffering"] == "no"


def test_inscreve_antes_do_snapshot_e_descarta_duplicatas(ambiente, monkeypatch):
    c, _, db, conectar = ambiente
    cadastrar(c)
    tarefa = perguntar(c)
    def conectar_fora_do_loop():
        with pytest.raises(RuntimeError, match="no running event loop"):
            asyncio.get_running_loop()
        return conectar()

    monkeypatch.setattr(main, "_conectar_db", conectar_fora_do_loop)
    server = fakeredis.FakeServer()
    r = fakeredis.FakeRedis(server=server)
    monkeypatch.setattr(main, "AsyncRedis", SimpleNamespace(from_url=lambda url: AsyncFakeRedis(server=server)))
    gravador = GravadorPostgres("nao-usada")
    gravador._conexao = conectar()
    gravador(tarefa, 1, Status(etapa="lendo"), "documentos")
    gravador(tarefa, 2, Status(etapa="escrevendo"), "documentos")
    r.set(f"seq:{tarefa}", 1)
    original = banco.ler_resultados_desde

    def snapshot_e_publicacao(*args, **kwargs):
        snapshot = original(*args, **kwargs)
        # Banco já foi lido. A inscrição deve estar ativa antes da publicação destes eventos.
        publicar(r, tarefa, Status(etapa="escrevendo"), gravar=gravador)
        publicar(r, tarefa, Concluido(versoes=Versoes()), gravar=gravador)
        return snapshot

    monkeypatch.setattr(banco, "ler_resultados_desde", snapshot_e_publicacao)
    try:
        resposta = c.get(f"/tarefas/{tarefa}/eventos")
        assert ids(resposta) == [1, 2, 3]
        assert db.execute("SELECT count(*) FROM resultados WHERE tarefa_id = %s", (tarefa,)).fetchone()[0] == 3
    finally:
        gravador._conexao.close()


def test_api_grava_tarefa_antes_de_enfileirar(ambiente, monkeypatch):
    c, _, db, conectar = ambiente
    cadastrar(c)

    def enfileirar(redis, usuario, pergunta, documento_id, tarefa_id):
        with conectar() as conn:
            row = conn.execute("SELECT conta_id::text, sessao_id, expira_em FROM tarefas WHERE id = %s",
                               (tarefa_id,)).fetchone()
            assert row and row[0] == usuario and row[1] is not None and row[2] is not None
        return tarefa_id

    monkeypatch.setattr(main.filas, "enfileirar_pergunta", enfileirar)
    tarefa = perguntar(c)
    assert db.execute("SELECT count(*) FROM tarefas WHERE id = %s", (tarefa,)).fetchone()[0] == 1


@pytest.mark.parametrize("cursor", ["abc", "-2", "1.5"])
def test_header_invalido_nao_abre_stream(ambiente, cursor):
    c, _, _, _ = ambiente
    cadastrar(c)
    tarefa = perguntar(c)
    assert c.get(f"/tarefas/{tarefa}/eventos", headers={"Last-Event-ID": cursor}).status_code == 400
