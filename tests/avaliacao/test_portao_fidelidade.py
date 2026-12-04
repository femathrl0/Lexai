"""Portão de fidelidade (CI, sem LLM): a corrigida passa limpa e a ruim é pega — prova de que a checagem enxerga."""
import pytest

from avaliacao import checagens_advogado
from avaliacao.conjuntos import carregar_regressao_bruto
from avaliacao.portao_fidelidade import main, verificar


def test_casos_gravados_passam():
    assert verificar(carregar_regressao_bruto()) == []


def test_portao_fidelidade_reprova_quando_checagem_cega(monkeypatch):
    monkeypatch.setattr(checagens_advogado, "erro_grave", lambda c: False)
    falhas = verificar(carregar_regressao_bruto())
    assert falhas and any("art542" in f and "ruim" in f for f in falhas)


def test_corrigida_com_erro_grave_reprova(monkeypatch):
    monkeypatch.setattr(checagens_advogado, "erro_grave", lambda c: True)
    assert any("corrigida" in f for f in verificar(carregar_regressao_bruto()))


def test_perda_tem_de_ser_notada_por_alguma_checagem(monkeypatch):
    monkeypatch.setattr(checagens_advogado, "checar", lambda *a, **k: {"memoria": False})
    falhas = verificar([c for c in carregar_regressao_bruto() if c["tipo"] == "perda"])
    assert falhas and "dispositivo_aviso_previo" in falhas[0]


def test_main_sai_com_1_na_falha(monkeypatch):
    main([])  # casos reais: não sai
    monkeypatch.setattr(checagens_advogado, "erro_grave", lambda c: False)
    with pytest.raises(SystemExit) as e:
        main([])
    assert e.value.code == 1
