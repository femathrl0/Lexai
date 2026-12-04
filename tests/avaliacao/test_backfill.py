"""Benchmarks antigos viram execuções do MLflow, com a data original e a origem; rodar duas vezes não duplica."""
import math

import pytest

from avaliacao.backfill_mlflow import FONTES, RAIZ, ExecucaoAntiga, coletar, enviar, numero


@pytest.mark.parametrize("padrao", list(FONTES))
def test_cada_adaptador_le_o_arquivo_real(padrao):
    arquivos = sorted(RAIZ.glob(padrao))
    assert arquivos, padrao
    for arq in arquivos:
        execucoes = FONTES[padrao](arq)
        assert execucoes, arq
        for e in execucoes:
            assert isinstance(e, ExecucaoAntiga) and e.experimento.startswith("lexai-historico-")
            assert e.metricas and all(isinstance(v, float) and math.isfinite(v) for v in e.metricas.values())
            assert len(e.data) == 10 and e.data[4] == "-" and e.origem == arq


def test_quatro_configuracoes_por_arquivo():
    arq = RAIZ / "avaliacao/configuracoes/resultados/2026-12-03_qwen3-8b.json"
    nomes = [e.parametros["configuracao"] for e in FONTES["avaliacao/configuracoes/resultados/*.json"](arq)]
    assert nomes == ["llm", "rag", "rag_reranker", "rag_reranker_verificador"]


@pytest.mark.parametrize("texto,esperado", [(0.5, {"valor": 0.5}), ("9/11", {"valor": 9 / 11, "numerador": 9.0,
                                            "denominador": 11.0}), ("0.912 / 0.9", {"valor": 0.912, "valor_2": 0.9}),
                                           ("modelos e prompt", {}), (True, {})])
def test_numero(texto, esperado):
    assert numero(texto) == pytest.approx(esperado)


@pytest.mark.mlflow
def test_enviar_e_idempotente(mlflow_local, tmp_path):
    origem = tmp_path / "x.json"
    origem.write_text("{}")
    execs = [ExecucaoAntiga("lexai-historico-teste", n, "2026-11-19", {"k": "v"}, {"m": 1.0}, origem) for n in "ab"]
    assert enviar(execs, mlflow_local) == 2
    assert enviar(execs, mlflow_local) == 0
    runs = mlflow_local.search_runs(experiment_names=["lexai-historico-teste"], output_format="list")
    assert len(runs) == 2
    r = runs[0]
    assert r.data.tags["backfill"] == "true" and r.data.tags["data_original"] == "2026-11-19"
    assert len(r.data.tags["origem_sha256"]) == 64 and r.data.tags["origem"].endswith("x.json")
    assert r.info.start_time == 1795046400000  # 2026-11-19T00:00Z: a execução aparece na data em que foi medida


def test_coletar_tudo():
    execucoes = coletar()
    assert len(execucoes) >= 30 and len({(e.experimento, e.nome) for e in execucoes}) == len(execucoes)


@pytest.mark.mlflow
def test_nome_da_execucao_fica_intacto(mlflow_local, tmp_path):
    origem = tmp_path / "y.json"
    origem.write_text("{}")
    nome = "Recuperação · legislação · nDCG@5 (dev, 9 perguntas)"
    enviar([ExecucaoAntiga("lexai-historico-teste", nome, "2026-12-03", {}, {"valor": 0.959}, origem)], mlflow_local)
    run = mlflow_local.search_runs(experiment_names=["lexai-historico-teste"], output_format="list")[0]
    assert run.info.run_name == nome
