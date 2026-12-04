"""Idade dos modelos em uso (ML Test Score Mo4): alerta acima do limite; sem data, não alerta, mas aparece."""
import json
from datetime import date

import pytest

from treino.idade_modelos import idade, main, relatorio
from worker.modelos.registro import ModeloEmUso

HOJE = date(2026, 12, 4)


def _m(nome, versao, origem="fixado", **kw):
    return ModeloEmUso(nome=nome, tipo="regras", versao=versao, origem=origem, **kw)


def test_versao_fixada_antiga_alerta():
    alertas = idade({"extrator_campos": _m("extrator_campos", "regex-campos@2026-08-01")}, HOJE)
    assert len(alertas) == 1 and "extrator_campos" in alertas[0] and "125 dias" in alertas[0]


def test_versao_recente_nao_alerta():
    assert idade({"extrator_campos": _m("extrator_campos", "regex-campos@2026-11-27")}, HOJE) == []


def test_data_do_mlflow_vale_para_versao_do_registro():
    m = _m("reranker", "3", origem="mlflow")
    assert idade({"reranker": m}, HOJE, datas_mlflow={"reranker": date(2026, 1, 2)})
    assert idade({"reranker": m}, HOJE, datas_mlflow={"reranker": date(2026, 11, 30)}) == []


def test_sem_data_nao_alerta_mas_aparece():
    m = ModeloEmUso(nome="embeddings", tipo="hf", versao="5617a9f61b02", origem="fixado", repo="BAAI/bge-m3",
                    revisao="5617a9f61b028005a4858fdac845db406aefb181")
    r = relatorio({"embeddings": m}, HOJE)
    assert r["alertas"] == [] and r["sem_data"] == ["embeddings"] and r["idades"] == {}


def test_limite_configuravel():
    m = {"x": _m("x", "r@2026-11-01")}
    assert idade(m, HOJE, limite_dias=30) and not idade(m, HOJE, limite_dias=90)


def test_cli_grava_e_sai_com_2_no_alerta(tmp_path, monkeypatch):
    import treino.idade_modelos as im

    monkeypatch.setattr(im, "_modelos_e_datas", lambda: ({"x": _m("x", "r@2026-01-01")}, {}))
    saida = tmp_path / "idade.json"
    with pytest.raises(SystemExit) as e:
        main(["--saida", str(saida), "--hoje", "2026-12-04"])
    assert e.value.code == 2 and json.loads(saida.read_text())["alertas"]
    monkeypatch.setattr(im, "_modelos_e_datas", lambda: ({"x": _m("x", "r@2026-11-30")}, {}))
    main(["--saida", str(saida), "--hoje", "2026-12-04"])
    assert json.loads(saida.read_text())["idades"] == {"x": 4}


def test_modelos_reais_incluem_o_motor():
    from treino.idade_modelos import _modelos_e_datas

    modelos, _ = _modelos_e_datas()
    assert "lexai-motor" in modelos and "extrator_campos" in modelos
