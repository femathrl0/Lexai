"""`python -m worker.motores` imprime o motor em uso (o DAG lexai_motor passa ao portão como --atual)."""
from worker import motores


def test_cli_imprime_o_motor_em_uso(monkeypatch, capsys):
    monkeypatch.setattr(motores, "resolver_motor", lambda: motores.MotorEscolhido("v36", "3", "mlflow"))
    motores.main()
    assert capsys.readouterr().out.strip().splitlines()[-1] == "v36"
