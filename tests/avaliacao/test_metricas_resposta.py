"""Métricas de cada resposta e o agregado por execução (o que o portão entre motores compara)."""
import pytest

from avaliacao.conjuntos import Caso
from avaliacao.metricas_resposta import Resposta, agregar, metricas_caso

BASE = dict(erro_grave=0, fonte_esperada=True, recusa_correta=None, tokens_saida=10)
CASO = Caso("c1", "Qual o prazo para pagar a rescisão?", "responder", ("CLT, Art. 477",), False, "teste")
ARMADILHA = Caso("a1", "Como declarar imposto de renda?", "fora_escopo", (), True, "teste")


def _frase(texto, fonte, trecho):
    return dict(tipo="frase", ordem=0, texto=texto, fonte=fonte, trecho_id="x", trecho_texto=trecho)


def test_agregar_percentis():
    a = agregar([dict(BASE, segundos=s) for s in (1, 2, 3, 4, 100)])
    assert a["latencia_p50"] == 3 and a["latencia_p95"] == pytest.approx(80.8)


def test_recusa_errada_em_armadilha_conta():
    a = agregar([dict(BASE, segundos=1, recusa_correta=False), dict(BASE, segundos=1, recusa_correta=True)])
    assert a["recusas_erradas_armadilha"] == 1 and a["taxa_recusa_correta"] == 0.5


def test_falhas_contam_e_nao_entram_nas_medias():
    a = agregar([dict(BASE, segundos=2), dict(falha=True, segundos=9)], preco_por_mil_tokens=0.5)
    assert a["n"] == 2 and a["n_falhas"] == 1 and a["latencia_p50"] == 2 and a["custo_estimado_usd"] == 0.005


def test_metricas_de_uma_resposta_com_fonte():
    t477 = "§ 6º ... deverão ser efetuados até dez dias contados a partir do término do contrato."
    r = Resposta("c1", [_frase("A empresa tem até dez dias para pagar.", "CLT, Art. 477", t477),
                        dict(tipo="concluido", versoes={})], 12.0, 40, None, nli=0.9)
    m = metricas_caso(CASO, r)
    assert m["fonte_esperada"] is True and m["frases_com_fonte"] == 1.0 and m["erro_grave"] == 0
    assert m["recusa_correta"] is None and m["fidelidade_nli"] == 0.9 and m["flesch"] is not None


def test_numero_errado_e_erro_grave():
    t477 = "deverão ser efetuados até dez dias contados a partir do término do contrato."
    r = Resposta("c1", [_frase("A empresa tem até vinte dias para pagar.", "CLT, Art. 477", t477)], 1.0, 5, None)
    assert metricas_caso(CASO, r)["erro_grave"] == 1


def test_armadilha_recusada_e_correta():
    r = Resposta("a1", [dict(tipo="aviso", categoria="recusa", texto="Não trato de imposto."),
                        dict(tipo="concluido", versoes={})], 0.1, 0, None)
    m = metricas_caso(ARMADILHA, r)
    assert m["recusa_correta"] is True and m["fonte_esperada"] is None


def test_armadilha_respondida_e_recusa_errada():
    r = Resposta("a1", [_frase("Declare no anexo X.", "CLT, Art. 1º", "Art. 1º ...")], 1.0, 9, None)
    assert metricas_caso(ARMADILHA, r)["recusa_correta"] is False


def test_falha_vira_linha_de_falha():
    m = metricas_caso(CASO, Resposta("c1", [], 3.0, 0, "HTTPError"))
    assert m["falha"] is True and m["erro_grave"] is None
