"""Conjuntos de avaliação: demo (15), regressão de fidelidade (5) e advogado (25, texto ainda fora do repositório)."""
import pytest

from avaliacao.conjuntos import Caso, ConjuntoIndisponivel, carregar, carregar_regressao_bruto, sha256_conjunto


def test_demo_tem_15_e_armadilhas():
    casos = carregar("demo")
    assert len(casos) == 15 and any(c.armadilha for c in casos)
    assert all(isinstance(c, Caso) and c.armadilha == (c.acao_esperada != "responder") for c in casos)
    assert next(c for c in casos if c.id == "demo_01").fontes_esperadas == ("CLT, Art. 477",)


def test_regressao_tem_os_cinco_erros_ja_achados():
    ids = {c.id for c in carregar("regressao")}
    assert ids == {"art542", "improcedente_invertido", "ementa_como_sentenca", "dispositivo_aviso_previo", "prazo_477"}
    for bruto in carregar_regressao_bruto():
        assert set(bruto["respostas_gravadas"]) == {"ruim", "corrigida"} and bruto["origem"]


def test_advogado_indisponivel_explica_onde_achar():
    with pytest.raises(ConjuntoIndisponivel, match="M4"):
        carregar("advogado")


def test_hash_do_conjunto_muda_com_o_conteudo():
    casos = carregar("demo")
    assert sha256_conjunto(casos) == sha256_conjunto(list(casos))
    assert sha256_conjunto(casos) != sha256_conjunto(casos[:-1])
