"""Regras da Triagem trazidas do lex_clt.ai: verbete do glossário e pedido do documento (docs/contribuicoes/
triagem-classificador-mcp.md). Desligadas por padrão; com as variáveis em "1", respondem sem busca nem LLM."""
import pytest

from contratos.agentes import EstadoTarefa
from worker.evidencia import decisao_processo as dp
from worker.evidencia import glossario
from worker.evidencia.agentes.orquestrador import categoria_da_triagem
from worker.evidencia.agentes.triagem import AgenteTriagem

DEFINICOES = {
    "O que significa petição inicial?": "Petição inicial", "o que é justa causa": "Justa causa",
    'O que quer dizer "trânsito em julgado"?': "Trânsito em julgado", "O que é FGTS?": "FGTS",
    "Qual o significado de preposto na justiça do trabalho?": "Preposto",
    "O que significa conclusos para despacho?": "Conclusos para despacho", "O que é liminar?": "Tutela de urgência",
    "Me explica o que é aviso prévio indenizado": "Aviso prévio indenizado",
    "O QUE SIGNIFICA PETIÇÃO INICIAL NO MEU PROCESSO?": "Petição inicial",
    "O que quer dizer conclusos para despacho no meu processo?": "Conclusos para despacho",
    "E OQUE É PETIÇÃO INICIAL?": "Petição inicial", "oq é preposto?": "Preposto",
    "Petição inicial?": "Petição inicial", "Petição inicial é o quê?": "Petição inicial",
    "Quero saber o que é preposto": "Preposto", "Petição quer dizer oq?": "Petição",
    "Quando aparece conclusos para despacho no processo, quer dizer o que?": "Conclusos para despacho",
    "Apareceu baixa definitiva, o que significa?": "Baixa definitiva",
}
NAO_SAO_DEFINICAO = [
    "O que é justa causa e quando posso ser demitido?", "Quanto tempo o juiz tem para dar o despacho?",
    "Tenho direito a aviso prévio se pedir demissão?", "O que é um bom salário?",
    "O que significa petição inicial no meu processo e quando o juiz vai decidir?",
    "O que é justa causa no meu caso, fui demitido?", "Como faço uma petição inicial?",
    "Petição inicial precisa de advogado?", "Quando sai o trânsito em julgado?",
]
SITUACOES = {
    "ISSO SIGNIFICA QUE O VALOR JA VAI SER PAGO PRA MIM?": "pagamento", "Quando vou receber o alvará?": "pagamento",
    "Quanto vou receber no meu processo?": "pagamento",
    "Ganhei a ação?": "resultado", "Saiu a sentença, ganhei?": "resultado",
    "Não entendi a sentença do meu processo": "resultado",
    "Saiu o acórdão do meu recurso, ganhei?": "recurso", "O tribunal negou provimento ao meu recurso, e agora?": "recurso",
    "Recebi uma intimação, o que eu faço?": "intimacao", "Fui citado numa ação trabalhista, e agora?": "intimacao",
    "Bloquearam minha conta por causa de um processo trabalhista": "bloqueio",
    "Fiz um acordo na justiça, quando recebo a primeira parcela?": "acordo",
    "Tenho prazo para fazer alguma coisa no meu processo?": "prazo",
    "O juiz deu um despacho no meu processo, o que quer dizer?": "decisao",
}
SEGUEM = ["Se eu pedir demissão, vou receber o FGTS?", "Qual o prazo para recorrer de uma sentença?",
          "Quanto tempo o juiz tem para dar o despacho?", "Acordo extrajudicial vale?",
          "Isso significa que tenho direito a férias?", "Perdi o emprego, tenho direito a seguro-desemprego?",
          "Quando vai ser pago o 13º salário?", "A empresa pode descontar parcelas do meu salário?",
          "Quais são os recursos na justiça do trabalho?", "Vou receber as horas extras na rescisão?"]


def _triar(pergunta):
    e = EstadoTarefa(tarefa_id="t", pergunta=pergunta)
    AgenteTriagem().executar(e)
    return e.triagem


@pytest.fixture
def ligadas(monkeypatch):
    monkeypatch.setenv("LEXAI_GLOSSARIO_TRIAGEM", "1")
    monkeypatch.setenv("LEXAI_PEDIR_DOCUMENTO", "1")


@pytest.fixture
def desligadas(monkeypatch):
    monkeypatch.delenv("LEXAI_GLOSSARIO_TRIAGEM", raising=False)
    monkeypatch.delenv("LEXAI_PEDIR_DOCUMENTO", raising=False)


@pytest.mark.parametrize("pergunta,termo", DEFINICOES.items())
def test_glossario_reconhece_so_a_definicao(pergunta, termo):
    assert glossario.verbete(pergunta)["termo"] == termo


@pytest.mark.parametrize("pergunta", NAO_SAO_DEFINICAO)
def test_glossario_nao_responde_pergunta_que_vai_alem_do_termo(pergunta):
    assert glossario.verbete(pergunta) is None


@pytest.mark.parametrize("pergunta,nome", SITUACOES.items())
def test_situacao_do_processo(pergunta, nome, ligadas):
    t = _triar(pergunta)
    assert t.acao == "consulta_individual" and f"situacao:{nome}" in t.sinais
    assert t.resposta_fixa.startswith("Para essa pergunta, eu preciso ler ")
    assert "foto" in t.resposta_fixa and "PDF" in t.resposta_fixa
    assert not t.segue_para_busca and categoria_da_triagem(t) == "documento"
    s = dp.por_nome(nome)
    if s.explicacao:
        assert s.explicacao in t.resposta_fixa


@pytest.mark.parametrize("pergunta", SEGUEM)
def test_pergunta_de_direito_nao_pede_documento(pergunta, ligadas):
    t = _triar(pergunta)
    assert "decisao_do_processo" not in t.sinais and t.acao != "glossario"


def test_documento_pedido_segue_a_situacao():
    casos = {"Saiu a sentença, ganhei?": "a sentença que o juiz expediu",
             "Saiu o acórdão do meu recurso, ganhei?": "o acórdão que o tribunal publicou",
             "Recebi uma intimação, o que eu faço?": "a intimação (ou a notificação) que você recebeu",
             "O juiz deu um despacho no meu processo, o que quer dizer?": "o despacho que o juiz expediu"}
    for pergunta, documento in casos.items():
        s = dp.situacao(pergunta)
        assert dp.responder(s, pergunta).startswith(f"Para essa pergunta, eu preciso ler {documento}.")


def test_verbete_na_triagem_sem_busca(ligadas):
    t = _triar("O que significa petição inicial?")
    assert t.acao == "glossario" and "glossario:peticao-inicial" in t.sinais
    assert t.resposta_fixa.startswith("Petição inicial: ") and "não substitui a análise de um advogado" in t.resposta_fixa
    assert not t.segue_para_busca and categoria_da_triagem(t) == "definicao"


def test_definicao_vem_antes_do_pedido_do_documento(ligadas):
    assert _triar("O que quer dizer conclusos para despacho no meu processo?").acao == "glossario"


@pytest.mark.parametrize("pergunta", ["O que significa petição inicial?", "Saiu a sentença, ganhei?",
                                      "Recebi uma intimação, o que eu faço?"])
def test_desligadas_nada_muda(pergunta, desligadas):
    t = _triar(pergunta)
    assert t.acao != "glossario" and "decisao_do_processo" not in t.sinais
    assert not any(s.startswith(("glossario:", "situacao:")) for s in t.sinais)
