"""responder_pergunta grava o resumo numérico da resposta no monitoramento, e falha de rastro não derruba nada."""
import fakeredis
import pytest

from tests.agentes.fakes import sistema
from tests.agentes.test_fluxo import BOA
from worker import pipelines
from worker.modelos import monitoramento
from worker.pipelines import responder_pergunta


@pytest.fixture
def orq_fake():
    return sistema([BOA])[0]


def test_responder_pergunta_grava_resumo(orq_fake):
    responder_pergunta("t1", "u1", "Meu CPF é 123.456.789-09. Quanto tempo de intervalo?", None,
                       redis=fakeredis.FakeRedis(), orquestrador=orq_fake)
    linhas = [linha for linha in monitoramento.ler() if linha["modelo"] == "resposta"]
    assert len(linhas) == 1 and linhas[0]["motor"] == "agentes" and "pergunta" not in linhas[0]
    assert linhas[0]["frases_liberadas"] == 2 and linhas[0]["tarefa"] != "t1"
    assert "123.456" not in str(linhas[0])


def test_falha_no_rastro_nao_derruba_a_resposta(orq_fake, monkeypatch):
    def quebra(*a, **kw):
        raise RuntimeError("rastro quebrou")

    from worker.motores import MotorAgentes

    monkeypatch.setattr(MotorAgentes, "etapas", quebra)
    responder_pergunta("t2", "u1", "Quanto tempo de intervalo?", None, redis=fakeredis.FakeRedis(), orquestrador=orq_fake)


def test_registrar_rastro_engole_erro(monkeypatch):
    from worker.modelos import rastro

    monkeypatch.setattr(rastro, "enviar_mlflow", lambda *a, **kw: 1 / 0)
    pipelines.registrar_rastro("t3", [], "agentes", "b1")  # não levanta


@pytest.mark.parametrize("nome", ["agentes", "v36"])
def test_responder_pergunta_despacha_pelo_motor(nome, motores_falsos):
    r = fakeredis.FakeRedis()
    responder_pergunta("t9", "u1", "Quanto tempo de intervalo para 8 horas?", None, redis=r, motor=motores_falsos[nome])
    linhas = [linha for linha in monitoramento.ler() if linha["modelo"] == "resposta"]
    assert len(linhas) == 1 and linhas[0]["motor"] == nome


def test_motor_do_worker_vem_da_resolucao(monkeypatch, motores_falsos):
    from worker.motores import MotorEscolhido

    monkeypatch.setattr(pipelines, "_MOTORES", {})
    monkeypatch.setattr(pipelines, "resolver_motor", lambda: MotorEscolhido("v36", "7", "mlflow"))
    monkeypatch.setattr(pipelines, "montar_motor", lambda escolha: motores_falsos[escolha.nome])
    assert pipelines._motor() is motores_falsos["v36"]
    assert pipelines._motor() is motores_falsos["v36"]  # cache por (nome, versão)
