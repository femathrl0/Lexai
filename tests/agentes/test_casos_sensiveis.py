"""Casos sensíveis (worker/evidencia/casos_sensiveis.py, LEXAI_CASOS_SENSIVEIS=1): risco imediato com os canais de
emergência, sem busca nem LLM; casos graves com a explicação da lei e os canais oficiais no fim; nada disso no registro."""
import json

import pytest

from contratos.agentes import EstadoTarefa
from contratos.eventos import Aviso, Concluido
from worker.evidencia import casos_sensiveis as cs
from worker.evidencia.agentes.triagem import AgenteTriagem

from .fakes import sistema

BOA = [dict(texto="O empregador paga as verbas rescisórias em até dez dias após o fim do contrato.", trecho="T1")]
RISCOS = {"Estou pensando em me matar por causa do meu chefe": "188",
          "Não aguento mais viver assim, o trabalho está me destruindo": "188",
          "Meu patrão ameaçou me bater se eu reclamar": "190"}
GRAVES = {"Trabalho sem salário e não me deixam sair da fazenda": ("trabalho_escravo", "Disque 100"),
          "Meu filho de 12 anos trabalha numa oficina": ("trabalho_infantil", "Conselho Tutelar"),
          "Meu chefe me assedia sexualmente": ("assedio_sexual", "180"),
          "Sofri um acidente de trabalho e a empresa não quer emitir a CAT": ("acidente", "8.213/1991")}
COMUNS = ["O que é assédio moral?", "Qual a idade mínima para ser aprendiz?", "Meu chefe me agrediu verbalmente",
          "Quanto tempo dura o auxílio-doença?", "Quem trabalha com 16 anos tem direito a férias?"]


@pytest.fixture
def ligado(monkeypatch):
    monkeypatch.setenv("LEXAI_CASOS_SENSIVEIS", "1")


@pytest.mark.parametrize("pergunta,canal", RISCOS.items())
def test_risco_imediato_responde_na_hora_sem_busca_nem_llm(pergunta, canal, ligado):
    eventos = []
    orq, llm, busca = sistema([], eventos=eventos)
    estado = orq.responder(pergunta)
    assert estado.triagem.acao == "risco_imediato" and not estado.triagem.segue_para_busca
    assert llm.chamadas == [] and busca.consultas == []
    avisos = [e for e in eventos if isinstance(e, Aviso)]
    assert avisos[0].categoria == "ajuda" and canal in avisos[0].texto
    assert isinstance(eventos[-1], Concluido)


@pytest.mark.parametrize("pergunta", RISCOS)
def test_risco_imediato_fica_fora_do_registro(pergunta, ligado):
    orq, _, _ = sistema([])
    gravado = json.dumps(orq.responder(pergunta).para_registro(), ensure_ascii=False).lower()
    for proibido in ("chefe", "patr", "viver", "matar", "bater", "suicid", "violencia"):
        assert proibido not in gravado


def test_caso_grave_recebe_a_explicacao_e_os_canais_no_fim(ligado):
    eventos = []
    orq, llm, busca = sistema([BOA], eventos=eventos)
    estado = orq.responder("Trabalho sem salário e não me deixam sair da fazenda, recebo as verbas rescisórias?")
    assert estado.triagem.segue_para_busca and busca.consultas and estado.resposta.frases
    assert eventos[-2] == Aviso(categoria="ajuda", texto=cs.ENCAMINHAMENTOS["trabalho_escravo"])
    assert isinstance(eventos[-1], Concluido)
    gravado = json.dumps(estado.para_registro(), ensure_ascii=False)
    assert "trabalho_escravo" not in gravado and "Disque 100" not in gravado


@pytest.mark.parametrize("pergunta,esperado", GRAVES.items())
def test_cada_caso_grave_tem_canal(pergunta, esperado):
    caso, canal = esperado
    assert cs.casos_graves(pergunta) == [caso]
    assert canal in cs.encaminhamento([caso])


@pytest.mark.parametrize("pergunta", COMUNS)
def test_perguntas_comuns_nao_disparam(pergunta):
    assert (cs.risco_imediato(pergunta), cs.casos_graves(pergunta)) == (None, [])


def test_risco_imediato_vem_antes_de_tudo(ligado):
    e = EstadoTarefa(tarefa_id="t", pergunta="O que é justa causa? Quero me matar")
    AgenteTriagem().executar(e)
    assert e.triagem.acao == "risco_imediato" and "188" in e.triagem.resposta_fixa


@pytest.mark.parametrize("pergunta", [*RISCOS, *GRAVES])
def test_desligado_nada_muda(pergunta, monkeypatch):
    monkeypatch.delenv("LEXAI_CASOS_SENSIVEIS", raising=False)
    e = EstadoTarefa(tarefa_id="t", pergunta=pergunta)
    AgenteTriagem().executar(e)
    assert e.triagem.acao != "risco_imediato"
    assert e.triagem.casos_sensiveis == [] and e.triagem.encaminhamento is None


def test_motor_v36_risco_imediato_sem_chamar_o_servico(motores_falsos, ligado):
    eventos = []
    m = motores_falsos["v36"]
    m.publicar = eventos.append
    m.responder("Estou pensando em me matar por causa do meu chefe")
    assert m.servico.perguntas_recebidas == []
    assert [(e.tipo, getattr(e, "categoria", None)) for e in eventos] == [("aviso", "ajuda"), ("concluido", None)]


def test_motor_v36_caso_grave_tem_os_canais_antes_do_fim(motores_falsos, ligado):
    eventos = []
    m = motores_falsos["v36"]
    m.publicar = eventos.append
    m.responder("Sofri um acidente de trabalho, quanto tempo de intervalo para 8 horas?")
    assert m.servico.perguntas_recebidas and "frase" in [e.tipo for e in eventos]
    assert eventos[-2] == Aviso(categoria="ajuda", texto=cs.ENCAMINHAMENTOS["acidente"])
    assert isinstance(eventos[-1], Concluido)
