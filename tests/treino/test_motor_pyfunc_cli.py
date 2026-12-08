"""CLI do registro do candidato (DAG lexai_motor): monta a ConfigMotor a partir da decisão do portão."""
import json

import pytest

from treino.motor_pyfunc import config_da_decisao, main


def _decisao(tmp_path, **kw):
    d = dict(vencedor="v36", desvio=False, motivo="x", vetos={}, ranking=["v36", "agentes"], run_id="run-portao", **kw)
    p = tmp_path / "decisao.json"
    p.write_text(json.dumps(d))
    return p


def test_config_da_decisao(tmp_path):
    c = config_da_decisao(json.loads(_decisao(tmp_path).read_text()), env={"LEXAI_CORPUS_VERSAO": "c@1"})
    assert (c.motor, c.avaliacao_run_id, c.corpus_versao, c.llm_backend) == ("v36", "run-portao", "c@1", "ollama")
    assert c.versao.startswith("v36@") and c.prompts and c.limiares["sustenta"] == 0.55


@pytest.mark.mlflow
def test_cli_registra_e_grava_a_versao(mlflow_local, tmp_path, capsys):
    saida = tmp_path / "motor_registrado.json"
    main(["--decisao", str(_decisao(tmp_path)), "--saida", str(saida)])
    v = json.loads(saida.read_text())["versao"]
    assert capsys.readouterr().out.strip().splitlines()[-1] == v
    assert str(mlflow_local.MlflowClient().get_model_version_by_alias("lexai-motor", "candidato").version) == v


def test_cli_no_desvio_nao_registra(tmp_path, capsys):
    saida = tmp_path / "m.json"
    p = _decisao(tmp_path)
    p.write_text(json.dumps({**json.loads(p.read_text()), "desvio": True}))
    with pytest.raises(SystemExit) as e:
        main(["--decisao", str(p), "--saida", str(saida)])
    assert e.value.code == 1 and not saida.exists()
