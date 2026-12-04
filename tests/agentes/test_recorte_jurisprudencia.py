import json
import re
from pathlib import Path

import pytest

from worker.evidencia import guardas
from worker.ingestao.jurisprudencia.recorte_demo import (
    LEI_POSTERIOR,
    SITUACAO,
    SITUACOES_FORA,
    aplicar_situacao,
    extrair_ementa,
    motivo_descarte,
)

RECORTE = Path(__file__).resolve().parents[2] / "corpus" / "jurisprudencia" / "recorte_demo.jsonl"


def _docs():
    return [json.loads(linha) for linha in RECORTE.read_text(encoding="utf-8").splitlines() if linha.strip()]


@pytest.mark.skipif(not RECORTE.exists(), reason="recorte não gerado")
def test_recorte_tem_formato_do_buscador_e_ids_unicos():
    docs = _docs()
    assert len(docs) > 100
    assert len({d["id"] for d in docs}) == len(docs)
    for d in docs:
        assert {"id", "tipo_fonte", "fonte", "texto", "versao"} <= d.keys()
        assert d["tipo_fonte"] in {"sumula", "ementa"} and d["texto"].strip()
    fontes = {d["fonte"] for d in docs}
    assert {"Súmula 244 do TST", "Súmula 462 do TST", "Súmula 441 do TST"} <= fontes  # usadas na bateria


@pytest.mark.skipif(not RECORTE.exists(), reason="recorte não gerado")
def test_recorte_sem_residuo_de_dado_pessoal():
    for d in _docs():
        texto = d["texto"] + " " + d["fonte"]
        for padrao in (guardas.CPF, guardas.CNPJ, guardas.EMAIL, guardas.PROCESSO_CNJ):
            assert not padrao.search(texto), (d["id"], padrao.pattern)
        assert not re.search(r"\b[A-Z]\.\s?[A-Z]\.", d["texto"]) or d["tipo_fonte"] == "sumula", d["id"]


def test_extrai_so_a_ementa_sem_cabecalho():
    teor = ("PODER JUDICIÁRIO\nRECORRENTE: MARIA DA SILVA\nADVOGADO: JOSE SOUZA\nEMENTA\n:\nAVISO PRÉVIO. PROPORCIONALIDADE"
            "\n. O aviso prévio proporcional ao tempo de serviço é devido na forma da lei, conforme a Súmula 441 do TST, "
            "e o recurso não merece provimento quanto ao ponto, mantida a sentença por seus próprios fundamentos.\n"
            "RELATÓRIO\nA reclamante MARIA DA SILVA ajuizou ação...")
    ementa = extrair_ementa(teor)
    assert ementa.startswith("AVISO PRÉVIO. PROPORCIONALIDADE.")
    assert "MARIA" not in ementa and "RELATÓRIO" not in ementa


def test_descarta_ementa_com_nome_ou_empresa():
    vocab = {"o", "recurso", "da", "reclamante", "foi", "provido", "aviso", "previo", "devido"}
    assert motivo_descarte("O recurso da reclamante L. V. H. S. foi provido.", vocab) == "iniciais_de_nome"
    assert motivo_descarte("O recurso da COMERCIAL XYZ LTDA foi provido.", vocab) == "nome_de_empresa"
    assert motivo_descarte("O recurso da reclamante Joana foi provido.", vocab) == "provavel_nome_proprio"
    assert motivo_descarte("Aviso prévio devido.", vocab) is None


@pytest.mark.skipif(not RECORTE.exists(), reason="recorte não gerado")
def test_recorte_sem_sumula_cancelada_suspensa_ou_em_quarentena():
    """Curadoria (#13): o recorte não pode trazer como vigente súmula que o catálogo do motor A marca como inativa."""
    situacao = json.loads(SITUACAO.read_text(encoding="utf-8"))["sumulas"]
    inativas = [d["fonte"] for d in _docs()
                if d["tipo_fonte"] == "sumula" and situacao.get(d["id"].rsplit("-", 1)[-1]) in SITUACOES_FORA]
    assert not inativas, inativas


@pytest.mark.skipif(not RECORTE.exists(), reason="recorte não gerado")
def test_recorte_leva_alerta_de_lei_posterior():
    alertas = json.loads(LEI_POSTERIOR.read_text(encoding="utf-8"))["precedentes"]
    for d in _docs():
        if d["tipo_fonte"] == "sumula" and f"TST-SUM-{d['id'].rsplit('-', 1)[-1]}" in alertas:
            assert "[Alerta de lei posterior:" in d["texto"], d["fonte"]


def test_aplicar_situacao_tira_inativas_marca_alerta_e_e_idempotente():
    docs = [dict(id="tst-sum-20", tipo_fonte="sumula", texto="Resilição contratual."),        # cancelada
            dict(id="tst-sum-228", tipo_fonte="sumula", texto="Insalubridade. Base de cálculo."),  # suspensa
            dict(id="tst-sum-90", tipo_fonte="sumula", texto="Horas in itinere."),             # quarentena
            dict(id="tst-sum-101", tipo_fonte="sumula", texto="Diárias de viagem."),           # lei posterior
            dict(id="tst-sum-244", tipo_fonte="sumula", texto="Gestante."),                    # vigente
            dict(id="trt10-abc", tipo_fonte="ementa", texto="Ementa.")]
    saida, contagem = aplicar_situacao(docs)
    assert [d["id"] for d in saida] == ["tst-sum-101", "tst-sum-244", "trt10-abc"]
    assert contagem["cancelada"] == contagem["suspensa"] == contagem["cancelamento_noticiado"] == 1
    assert "[Alerta de lei posterior:" in saida[0]["texto"] and saida[1]["texto"] == "Gestante."
    de_novo, _ = aplicar_situacao(saida)
    assert de_novo == saida
