"""Os dois motores emitem o mesmo contrato de eventos: o backend e o frontend não sabem qual respondeu."""
import pytest

from contratos.eventos import EVENTO
from worker.modelos.rastro import Etapa

PERGUNTA = "Quanto tempo de intervalo para 8 horas?"


@pytest.mark.parametrize("motor", ["agentes", "v36"])
def test_mesmo_contrato_de_eventos(motor, motores_falsos):
    eventos = []
    m = motores_falsos[motor]
    m.publicar = eventos.append
    m.responder(PERGUNTA, tarefa_id="t1")
    tipos = [e.tipo for e in eventos]
    assert all(EVENTO.validate_python(e.model_dump()) for e in eventos)
    assert tipos[-1] == "concluido" and "frase" in tipos and eventos[-1].versoes.motor == motor


@pytest.mark.parametrize("motor", ["agentes", "v36"])
def test_etapas_de_cada_motor(motor, motores_falsos):
    m = motores_falsos[motor]
    m.publicar = lambda e: None
    etapas = m.etapas(m.responder(PERGUNTA, tarefa_id="t1"))
    assert etapas and all(isinstance(e, Etapa) for e in etapas) and etapas[0].nome == "triagem"
    if motor == "v36":
        assert etapas[-1].nome == "servico"


def test_v36_recebe_pergunta_mascarada(motores_falsos):
    m = motores_falsos["v36"]
    m.publicar = lambda e: None
    m.responder("Sou João, CPF 123.456.789-00, quanto de intervalo?")
    assert "123.456.789-00" not in m.servico.perguntas_recebidas[0]


def test_v36_recusa_sem_chamar_servico(motores_falsos):
    eventos = []
    m = motores_falsos["v36"]
    m.publicar = eventos.append
    m.responder("Como declarar imposto de renda sobre dividendos?")  # fora do escopo na Triagem real
    assert m.servico.perguntas_recebidas == []
    assert [e.tipo for e in eventos] == ["aviso", "concluido"] and eventos[-1].versoes.motor == "v36"


def test_v36_recolhe_o_registro_sem_perder_o_registrador_original(motores_falsos):
    gravados = []
    m = motores_falsos["v36"]
    m.servico.registrar = gravados.append
    m.publicar = lambda e: None
    resultado = m.responder(PERGUNTA)
    assert len(gravados) == 1 and m.servico.registrar == gravados.append
    assert [e.nome for e in m.etapas(resultado)][-1] == "servico"
