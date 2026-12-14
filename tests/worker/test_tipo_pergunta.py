"""Classificador do tipo da pergunta (processo × direitos) e a rota que põe os artigos de processo na frente."""
import numpy as np
import pytest

from worker.evidencia import tipo_pergunta as tp


def _unidade(meta):
    return {"chunks": [{"metadata": meta}]}


@pytest.mark.parametrize("meta,esperado", [
    ({"referencia": "CLT, Art. 818"}, True),
    ({"referencia": "CLT, Art. 625-D"}, True),
    ({"referencia": "CPC, Art. 1.003"}, True),
    ({"referencia": "CLT, Art. 477"}, False),
    ({"referencia": "CLT, Art. 911"}, False),
    ({"referencia": "Súmula 331 do TST"}, False),
    ({}, False),
    (None, False),
])
def test_artigo_de_processo_no_indice_unico(meta, esperado):
    assert tp.artigo_de_processo(meta) is esperado


def test_artigo_de_processo_na_busca_legada():
    assert tp.artigo_de_processo({"caminho_relativo": tp.CLT, "artigo_ref": "Art. 840"})
    assert not tp.artigo_de_processo({"caminho_relativo": tp.CLT, "artigo_ref": "Art. 59"})
    assert tp.artigo_de_processo({"caminho_relativo": tp.CPC})


def test_rota_desligada_por_padrao(monkeypatch):
    monkeypatch.delenv("LEXAI_ROTA_PROCESSO", raising=False)
    assert tp.rota_de_processo({}) is None
    monkeypatch.setenv("LEXAI_ROTA_PROCESSO", "1")
    assert tp.rota_de_processo({}) == "auto"
    assert tp.rota_de_processo({"priorizar_legislacao": "processo"}) == "processo"


def test_priorizar_so_quando_processual():
    lei = [_unidade({"referencia": "CLT, Art. 477"}), _unidade({"referencia": "CLT, Art. 818"}),
           _unidade({"referencia": "CLT, Art. 59"}), _unidade({"referencia": "CPC, Art. 1.003"})]
    por_fonte = {"legislacao": list(lei)}
    tp.priorizar_processo(por_fonte, "auto", {"tipo": None})
    assert por_fonte["legislacao"] == lei
    tp.priorizar_processo(por_fonte, "auto", {"tipo": "processual"})
    refs = [u["chunks"][0]["metadata"]["referencia"] for u in por_fonte["legislacao"]]
    assert refs == ["CLT, Art. 818", "CPC, Art. 1.003", "CLT, Art. 477", "CLT, Art. 59"]  # ordem estável


def test_modelo_exportado_carrega_e_classifica():
    m = tp.carregar()
    assert m is not None and m.versao == "tipo-pergunta-v1" and m.limiar == pytest.approx(0.51)
    v = np.zeros(len(m.pesos), dtype=np.float32)
    tipo, p = m.tipo(v)
    assert 0.0 <= p <= 1.0 and tipo in ("processual", None)
