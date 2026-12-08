"""Smoke test pós-promoção pela API real (login → pergunta → SSE), com transporte falso."""
import json

import httpx
import pytest

from treino.smoke import main, smoke

FRASE = dict(tipo="frase", ordem=0, texto="A empresa tem dez dias para pagar.", trecho_id="lei:477",
             trecho_texto="...", fonte="Art. 477 da CLT")
CONCLUIDO = dict(tipo="concluido", versoes=dict(motor="v36"))


def _sse(*eventos):
    return "".join(f"data: {json.dumps(dict(seq=i + 1, **e), ensure_ascii=False)}\n\n" for i, e in enumerate(eventos))


def _cliente(eventos=(FRASE, CONCLUIDO), login=200, vistos=None):
    def handler(req: httpx.Request) -> httpx.Response:
        if vistos is not None:
            vistos.append((req.method, req.url.path, req.headers.get("authorization")))
        if req.url.path == "/auth/login":
            # Desde o #142 o login só grava o cookie de sessão (HttpOnly e Secure em produção), sem token no corpo.
            if login != 200:
                return httpx.Response(login, json={"detail": "não"})
            return httpx.Response(200, json={"conta_id": "c1", "expira_em": "2026-12-08T15:00:00+00:00"},
                                  headers={"set-cookie": "lexai_sessao=tok; HttpOnly; Secure; Path=/; SameSite=lax"})
        if req.url.path == "/tarefas/perguntas":
            return httpx.Response(200, json={"tarefa_id": "t1"})
        if req.url.path == "/tarefas/t1/eventos":
            return httpx.Response(200, text=_sse(*eventos), headers={"content-type": "text/event-stream"})
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_frase_com_fonte_passa_e_motivo_sem_texto():
    vistos = []
    ok, motivo = smoke("http://api", "u@x", "s", "Qual o prazo?", cliente=_cliente(vistos=vistos))
    assert ok and motivo == "1 frases com fonte, motor=v36"
    assert FRASE["texto"] not in motivo and FRASE["fonte"] not in motivo
    assert vistos[1] == ("POST", "/tarefas/perguntas", "Bearer tok") and vistos[2][2] == "Bearer tok"


def test_so_aviso_sem_fonte_reprova():
    aviso = dict(tipo="aviso", categoria="sem_fonte", texto="Não encontrei fonte.")
    ok, motivo = smoke("http://api", "u", "s", "p", cliente=_cliente((aviso, CONCLUIDO)))
    assert not ok and "0 frases com fonte" in motivo


def test_frase_com_fonte_vazia_nao_conta():
    ok, _ = smoke("http://api", "u", "s", "p", cliente=_cliente(({**FRASE, "fonte": ""}, CONCLUIDO)))
    assert not ok


def test_erro_reprova_sem_a_mensagem():
    erro = dict(tipo="erro", mensagem="falhou com o texto da pessoa", o_que_fazer="tente de novo")
    ok, motivo = smoke("http://api", "u", "s", "p", cliente=_cliente((erro,)))
    assert not ok and motivo == "evento erro" and "texto da pessoa" not in motivo


def test_login_recusado():
    assert smoke("http://api", "u", "s", "p", cliente=_cliente(login=401)) == (False, "login recusado")


def test_fluxo_sem_concluido_reprova():
    ok, motivo = smoke("http://api", "u", "s", "p", cliente=_cliente((FRASE,)))
    assert not ok and "sem concluido" in motivo


def test_cli_le_credenciais_do_ambiente_e_sai_com_1(monkeypatch):
    import treino.smoke as m

    chamadas = []
    monkeypatch.setenv("LEXAI_SMOKE_USUARIO", "u@x")
    monkeypatch.setenv("LEXAI_SMOKE_SENHA", "segredo")
    monkeypatch.setattr(m, "smoke", lambda api, u, s, p, **k: chamadas.append((api, u, s, p)) or (False, "x"))
    with pytest.raises(SystemExit) as e:
        main(["--api", "http://api", "--pergunta-demo", "q_test_01"])
    assert e.value.code == 1 and chamadas[0][:3] == ("http://api", "u@x", "segredo") and "insalubr" in chamadas[0][3]


def test_cli_sem_credenciais_falha(monkeypatch):
    monkeypatch.delenv("LEXAI_SMOKE_USUARIO", raising=False)
    monkeypatch.delenv("LEXAI_SMOKE_SENHA", raising=False)
    with pytest.raises(SystemExit) as e:
        main(["--api", "http://api", "--pergunta-demo", "q_test_01"])
    assert e.value.code not in (0, None)


def test_login_sem_cookie_reprova_sem_estourar():
    def handler(req):
        return httpx.Response(200, json={"conta_id": "c1"}) if req.url.path == "/auth/login" else httpx.Response(404)

    cliente = httpx.Client(transport=httpx.MockTransport(handler))
    assert smoke("http://api", "u", "s", "p", cliente=cliente) == (False, "login sem cookie de sessão")
