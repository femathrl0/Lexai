"""Políticas de autenticação que rodam sem serviços externos no CI."""
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import fakeredis
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend import auth, banco, main


@pytest.fixture
def cliente(monkeypatch):
    redis = fakeredis.FakeRedis()
    anteriores = main.app.dependency_overrides.copy()
    main.app.dependency_overrides.clear()
    main.app.dependency_overrides[main.get_redis] = lambda: redis
    monkeypatch.setattr(main.config, "database_url", "postgresql://teste")
    yield TestClient(main.app), redis
    main.app.dependency_overrides.clear()
    main.app.dependency_overrides.update(anteriores)


def test_cadastro_exige_versao_atual_antes_de_criar_conta(cliente, monkeypatch):
    criar = MagicMock()
    monkeypatch.setattr(banco, "criar_conta", criar)
    c, _ = cliente
    for extra in ({}, {"termos_versao": "antiga"}):
        r = c.post("/auth/registrar", json={"email": "a@exemplo.com", "senha": "senha123", **extra})
        assert r.status_code == 400
    criar.assert_not_called()


def test_sessao_obrigatoria_e_csrf_bloqueado(cliente):
    c, _ = cliente
    assert c.post("/tarefas/perguntas", json={"pergunta": "FGTS?"}).status_code == 401
    assert c.post("/auth/visitante", json={"termos_versao": banco.TERMOS_VERSAO},
                  headers={"Origin": "https://outro.exemplo"}).status_code == 403


@pytest.mark.parametrize("email", ["x@", "@exemplo.com", "x@@exemplo.com", "a b@exemplo.com", "a@-exemplo.com"])
def test_email_invalido_nao_cria_conta(email):
    conn = MagicMock()
    with pytest.raises(ValueError, match="E-mail inválido"):
        banco.criar_conta(conn, email, "senha123")
    conn.execute.assert_not_called()


def test_limite_usa_redis_compartilhado():
    r = fakeredis.FakeRedis()
    auth.limitar_tentativas(r, "cadastro:ip", limite=2)
    auth.limitar_tentativas(r, "cadastro:ip", limite=2)
    with pytest.raises(HTTPException) as erro:
        auth.limitar_tentativas(r, "cadastro:ip", limite=2)
    assert erro.value.status_code == 429
    assert 0 < r.ttl(next(r.scan_iter())) <= 900
    auth.limitar_tentativas(r, "outro:ip", limite=2)


@pytest.mark.parametrize("dono,usuario,permitido", [
    (("ana", "s1"), "rafael", False), (("ana", "s1"), "ana", True),
    ((None, "s1"), "visitante:s2", False), ((None, "s1"), banco.dono_visitante("s1"), True),
    ((None, None), "anonimo", False),
])
def test_dono_nunca_libera_tarefa_sem_identidade(dono, usuario, permitido):
    conn = MagicMock()
    conn.execute.return_value.fetchone.return_value = dono
    assert banco.verificar_dono_tarefa(conn, "t1", usuario) is permitido


def test_pergunta_e_sse_alheios_sao_recusados_antes_do_worker(cliente, monkeypatch):
    from fastapi import Request

    c, _ = cliente

    def usuario(request: Request):
        request.state.sessao_id = "s1"
        return "ana"

    main.app.dependency_overrides[main.usuario_atual] = usuario
    monkeypatch.setattr(main, "_conectar_db", MagicMock())
    monkeypatch.setattr(banco, "verificar_dono_tarefa", lambda *a: False)
    fila = MagicMock()
    monkeypatch.setattr(main.filas, "enfileirar_pergunta", fila)
    assert c.post("/tarefas/perguntas", json={"pergunta": "Qual o resultado?", "documento_id": "de-outro"}).status_code == 403
    assert c.get("/tarefas/de-outro/eventos").status_code == 403
    fila.assert_not_called()


def test_worker_nao_recria_cache_excluido_ou_expirado():
    from contratos.agentes import DocumentoAnalisado
    from worker import trechos_usuario

    doc = DocumentoAnalisado(modalidade="pdf", origem="nativo", paginas=1,
                            qualidade_leitura=1.0, legivel=True, trechos=[])
    r = fakeredis.FakeRedis()
    r.set("apagada:t1", "1")
    trechos_usuario.gravar(r, "ana", "t1", doc)
    assert r.get("trechos_usuario:ana:t1") is None
    r.set("privacidade:t2", str(int((datetime.now(UTC) - timedelta(seconds=1)).timestamp())))
    trechos_usuario.gravar(r, "ana", "t2", doc)
    assert r.get("trechos_usuario:ana:t2") is None


def test_origens_com_espacos_e_campos_vazios(cliente, monkeypatch):
    c, _ = cliente
    origens = main.origens_permitidas("http://localhost:5173, http://localhost:4173, ,")
    assert origens == ["http://localhost:5173", "http://localhost:4173"]
    monkeypatch.setattr(main, "ORIGENS", origens)
    for origem in origens:
        assert c.post("/auth/logout", headers={"Origin": origem}).status_code == 200
    assert c.post("/auth/logout", headers={"Origin": "http://localhost:4174"}).status_code == 403


def test_upload_revogado_sem_job_retorna_401():
    r = fakeredis.FakeRedis()
    r.set("apagada:t1", "1")
    with pytest.raises(HTTPException) as erro:
        main.remover_enfileiramento_revogado(r, "t1")
    assert erro.value.status_code == 401


def test_fases_destacam_apenas_os_passos_da_sumula_425():
    fases = main.listar_fases()["fases"]
    avisos = {f["id"]: f["aviso_sumula_425"] for f in fases if f.get("aviso_sumula_425")}
    assert set(avisos) == {"sentenca", "recurso_ordinario"}
    for fase in fases:
        if fase["id"] in avisos:
            assert any(p["fonte"].get("sumula") == "425" and p["texto"] == avisos[fase["id"]]
                       for p in fase["passos"])
