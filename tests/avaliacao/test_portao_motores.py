"""Portão entre motores: veto absoluto, depois fonte esperada e NLI; a latência só desempata."""
import json

import pytest

from avaliacao.portao_motores import Decisao, decidir, juntar, main

OK = {"regressao.erros_graves": 0, "regressao.n_falhas": 0, "demo.n_falhas": 0, "demo.recusas_erradas_armadilha": 0,
      "demo.taxa_fonte_esperada": 0.8, "demo.fidelidade_nli": 0.8, "demo.latencia_p50": 30.0}
MELHOR = {**OK, "demo.taxa_fonte_esperada": 0.95, "demo.fidelidade_nli": 0.95, "demo.latencia_p50": 5.0}
VETADO = {**OK, "regressao.erros_graves": 2}


def test_veto_por_erro_grave():
    d = decidir({"agentes": OK, "v36": {**MELHOR, "regressao.erros_graves": 1}})
    assert d.vencedor == "agentes" and d.vetos["v36"] == ["regressao.erros_graves=1"] and not d.desvio


def test_melhor_sem_veto_vence():
    d = decidir({"agentes": OK, "v36": MELHOR})
    assert isinstance(d, Decisao) and d.vencedor == "v36" and d.ranking == ["v36", "agentes"] and d.vetos == {}


def test_fonte_antes_de_nli():
    d = decidir({"agentes": {**OK, "demo.taxa_fonte_esperada": .9, "demo.fidelidade_nli": .7},
                 "v36": {**OK, "demo.taxa_fonte_esperada": .8, "demo.fidelidade_nli": .99}})
    assert d.vencedor == "agentes"


def test_latencia_so_desempata():
    d = decidir({"agentes": {**OK, "demo.latencia_p50": 60.0}, "v36": {**OK, "demo.latencia_p50": 9.0}})
    assert d.vencedor == "v36" and "latência" in d.motivo


def test_nenhum_passa_fica_atual():
    d = decidir({"agentes": VETADO, "v36": VETADO})
    assert (d.vencedor, d.desvio, d.ranking) == ("agentes", True, [])
    assert decidir({"agentes": VETADO, "v36": VETADO}, atual="v36").vencedor == "v36"


@pytest.mark.parametrize("chave,valor", [("demo.recusas_erradas_armadilha", 1), ("demo.n_falhas", 1),
                                         ("regressao.n_falhas", 2)])
def test_outros_vetos(chave, valor):
    d = decidir({"agentes": OK, "v36": {**MELHOR, chave: valor}})
    assert d.vencedor == "agentes" and f"{chave}={valor}" in d.vetos["v36"]


def test_metrica_ausente_e_veto():
    d = decidir({"agentes": OK, "v36": {k: v for k, v in MELHOR.items() if k != "demo.fidelidade_nli"}})
    assert d.vencedor == "agentes" and "v36" in d.vetos
    d = decidir({"agentes": OK, "v36": {**MELHOR, "demo.taxa_fonte_esperada": None}})
    assert d.vetos["v36"] == ["demo.taxa_fonte_esperada ausente"]


def test_juntar_prefixa_pelo_conjunto(tmp_path):
    a = tmp_path / "a.json"
    b = tmp_path / "b.json"
    a.write_text(json.dumps({"conjunto": "regressao", "agregado": {"erros_graves": 0, "n_falhas": 0}, "run_id": "r1"}))
    b.write_text(json.dumps({"conjunto": "demo", "agregado": {"n_falhas": 0, "latencia_p50": 3}, "run_id": "r2"}))
    metricas, runs = juntar([a, b])
    assert metricas == {"regressao.erros_graves": 0, "regressao.n_falhas": 0, "demo.n_falhas": 0,
                        "demo.latencia_p50": 3}
    assert runs == {"regressao": "r1", "demo": "r2"}


@pytest.mark.mlflow
def test_cli_registra_e_sai_com_zero_no_desvio(mlflow_local, tmp_path, capsys):
    args = []
    for motor, erros in (("agentes", 1), ("v36", 3)):
        for conjunto in ("regressao", "demo"):
            ag = {k.split(".", 1)[1]: v for k, v in OK.items() if k.startswith(conjunto + ".")}
            if conjunto == "regressao":
                ag["erros_graves"] = erros
            p = tmp_path / f"{motor}-{conjunto}.json"
            p.write_text(json.dumps({"conjunto": conjunto, "agregado": ag, "run_id": f"{motor}-{conjunto}-run"}))
            args += ["--resultado", f"{motor}={p}"]
    main([*args, "--saida", str(tmp_path / "decisao.json")])  # não levanta SystemExit: desvio não é erro
    run_id = capsys.readouterr().out.strip().splitlines()[-1]
    run = mlflow_local.get_run(run_id)
    assert run.data.tags["portao"] == "desvio" and run.data.tags["vencedor"] == "agentes"
    assert run.data.tags["avaliacao.v36.demo"] == "v36-demo-run"
    assert run.info.run_name.startswith("portao-")
    decisao = json.loads((tmp_path / "decisao.json").read_text())
    assert decisao["desvio"] is True and decisao["run_id"] == run_id
