"""Meta-avaliação: quanto cada avaliador concorda com o especialista (o juiz 27B aprovou as 25 que o advogado reprovou)."""
import json

import pytest

from avaliacao.meta_avaliacao import concordancia, main, nli_pares_ouro


def test_numeros_do_advogado():
    c = concordancia()
    assert c["juiz_27b"]["concordancia"] == 0.0 and c["regras"]["concordancia"] == pytest.approx(10 / 25)
    assert c["juiz_27b"]["n"] == 25 and c["regras"]["n"] == 25


def test_gabarito_so_com_reprovacoes_declara_a_limitacao():
    c = concordancia()
    assert c["regras"]["especificidade"] == c["regras"]["concordancia"]
    assert c["limitacao"] == "gabarito só com reprovações"


def test_nli_no_limiar_em_uso():
    n = nli_pares_ouro()
    assert n["limiar"] == 0.55 and n["precisao"] == pytest.approx(0.912) and n["recall"] == pytest.approx(0.912)
    assert n["n"] == 105 and "janela_lexical_20" in n["arquivo"]


def test_limiar_lido_e_o_da_validacao():
    from worker.evidencia.agentes.validacao import LIMIAR_SUSTENTA

    assert nli_pares_ouro()["limiar"] == LIMIAR_SUSTENTA


@pytest.mark.mlflow
def test_cli_grava_relatorio_e_execucao(mlflow_local, tmp_path, capsys):
    saida = tmp_path / "meta.json"
    main(["--saida", str(saida)])
    run = mlflow_local.get_run(capsys.readouterr().out.strip().splitlines()[-1])
    assert run.data.metrics["juiz_27b.concordancia"] == 0.0 and run.data.metrics["nli.precisao"] == pytest.approx(0.912)
    assert mlflow_local.get_experiment(run.info.experiment_id).name == "lexai-meta-avaliacao"
    assert json.loads(saida.read_text())["concordancia"]["regras"]["n"] == 25
