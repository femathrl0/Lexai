"""O rastro de cada resposta vira um trace no MLflow, e a falta do MLflow nunca derruba a resposta."""
import time

import pytest

from worker.modelos.rastro import Etapa, enviar_mlflow

ETAPAS_3 = [Etapa("triagem", 3.0, dict(acao="responder", sinais="", n_sinais=0)),
            Etapa("pesquisa", 800.0, dict(n_trechos=2, buscador="falso:1")),
            Etapa("validacao", 400.0, dict(n_aprovadas=2, n_reprovadas=0, devolucao=False))]


@pytest.fixture(autouse=True)
def _rastro_ligado(monkeypatch):
    monkeypatch.delenv("LEXAI_RASTRO", raising=False)


@pytest.mark.mlflow
def test_trace_tem_um_filho_por_etapa(mlflow_local):
    tid = enviar_mlflow(ETAPAS_3, motor="agentes", versao="b1", tarefa_id="t1", mlflow=mlflow_local)
    mlflow_local.flush_trace_async_logging()
    tr = mlflow_local.get_trace(tid)
    assert [s.name for s in tr.data.spans][1:] == ["triagem", "pesquisa", "validacao"]
    raiz = tr.data.spans[0]
    assert raiz.attributes["motor"] == "agentes" and raiz.attributes["frases_liberadas"] == 2
    assert raiz.attributes["tarefa"] != "t1"  # só o hash da tarefa


@pytest.mark.mlflow
def test_tipos_e_tempos_dos_spans(mlflow_local):
    tid = enviar_mlflow(ETAPAS_3, motor="agentes", versao="b1", tarefa_id="t1", mlflow=mlflow_local)
    mlflow_local.flush_trace_async_logging()
    raiz, triagem, pesquisa, validacao = mlflow_local.get_trace(tid).data.spans
    assert raiz.span_type == "CHAIN" and triagem.span_type == "AGENT" and pesquisa.span_type == "RETRIEVER"
    assert pesquisa.start_time_ns == triagem.end_time_ns  # cascata: cada etapa começa quando a anterior termina
    assert (pesquisa.end_time_ns - pesquisa.start_time_ns) == 800_000_000
    assert raiz.end_time_ns == validacao.end_time_ns


def test_mlflow_fora_do_ar_nao_derruba(monkeypatch):
    monkeypatch.setenv("MLFLOW_TRACKING_URI", "http://127.0.0.1:9")  # porta fechada
    t0 = time.monotonic()
    assert enviar_mlflow(ETAPAS_3, motor="agentes", versao="b1", tarefa_id="t1") is None
    assert time.monotonic() - t0 < 4


def test_sem_uri_nao_envia(monkeypatch):
    monkeypatch.delenv("MLFLOW_TRACKING_URI", raising=False)
    assert enviar_mlflow(ETAPAS_3, motor="agentes", versao="b1", tarefa_id="t1") is None


def test_desligado_por_variavel(monkeypatch, mlflow_local):
    monkeypatch.setenv("LEXAI_RASTRO", "0")
    assert enviar_mlflow(ETAPAS_3, motor="agentes", versao="b1", tarefa_id="t1", mlflow=mlflow_local) is None


def test_erro_do_mlflow_nao_sobe():
    class Quebrado:
        def start_span_no_context(self, **kw):
            raise RuntimeError("store caiu")

    assert enviar_mlflow(ETAPAS_3, motor="agentes", versao="b1", tarefa_id="t1", mlflow=Quebrado()) is None


@pytest.mark.mlflow
def test_traces_vao_para_o_experimento_das_respostas(mlflow_local):
    tid = enviar_mlflow(ETAPAS_3, motor="agentes", versao="b1", tarefa_id="t1", mlflow=mlflow_local)
    mlflow_local.flush_trace_async_logging()
    exp = mlflow_local.get_experiment_by_name("lexai-respostas")
    assert exp is not None and mlflow_local.get_trace(tid).info.experiment_id == exp.experiment_id
