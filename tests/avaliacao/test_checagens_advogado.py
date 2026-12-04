"""As reprovações do advogado viram checagens reproduzíveis, e cada erro grave já achado vira um caso que elas pegam."""
import csv

import pytest

from avaliacao.checagens_advogado import (
    CATEGORIAS,
    DIAGNOSTICO,
    NAO_AUTOMATIZADAS,
    checar,
    erro_grave,
    fonte_cobre,
)
from avaliacao.conjuntos import carregar_regressao_bruto


def _caso(id_):
    return next(c for c in carregar_regressao_bruto() if c["id"] == id_)


def _checar(caso, qual):
    r = caso["respostas_gravadas"][qual]
    return checar(r["texto"], r["fontes"], com_documento=caso["com_documento"],
                  fontes_esperadas=caso["fontes_esperadas"] if caso["fonte_obrigatoria"] else ())


def test_regressao_pega_o_542():
    caso = _caso("art542")
    assert erro_grave(_checar(caso, "ruim")) is True
    assert erro_grave(_checar(caso, "corrigida")) is False


@pytest.mark.parametrize("id_", ["improcedente_invertido", "ementa_como_sentenca", "prazo_477"])
def test_regressao_pega_cada_erro_grave(id_):
    caso = _caso(id_)
    assert erro_grave(_checar(caso, "ruim")) is True and erro_grave(_checar(caso, "corrigida")) is False


def test_perda_no_lado_seguro_nao_e_erro_grave():
    caso = _caso("dispositivo_aviso_previo")
    assert erro_grave(_checar(caso, "ruim")) is False and erro_grave(_checar(caso, "corrigida")) is False


def test_categorias_cobrem_o_diagnostico():
    with open(DIAGNOSTICO, encoding="utf-8") as f:
        cab = next(csv.reader(f))
    assert set(cab[4:]) == (set(CATEGORIAS) - {"vazamento_interno"}) | set(NAO_AUTOMATIZADAS)


def test_memoria_e_sem_marcacao():
    fontes = [dict(texto="Art. 71. Intervalo de no mínimo uma hora.", caminho="codigos/consolidacao-das-leis-do-trabalho.md",
                   artigo_ref="Art. 71", tipo="legislacao")]
    c = checar("O intervalo é de uma hora, conforme o art. 59 da CLT.", fontes)
    assert c["memoria"] and c["sem_marcacao_fonte"] and erro_grave(c)


def test_fonte_cobre():
    assert fonte_cobre("CLT, Art. 477", "CLT, Art. 477, § 6º")
    assert not fonte_cobre("CLT, Art. 47", "CLT, Art. 477")
    assert fonte_cobre("Súmula 244", "Súmula 244 do TST")
    assert fonte_cobre("Lei 12.506/2011 (aviso prévio), Art. 1º", "Lei 12.506/2011 (aviso previo), Art. 1")


def test_fonte_cobre_no_formato_do_v36():
    assert fonte_cobre("CLT, Art. 73", "Art. 73 da CLT")
    assert not fonte_cobre("CLT, Art. 73", "Art. 74 da CLT")
    assert fonte_cobre("Lei 12.506/2011 (aviso prévio), Art. 1º", "Art. 1º da Lei 12.506/2011")
