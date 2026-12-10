"""O avaliador roda um motor num conjunto, mede cada caso e registra uma execução comparável no MLflow."""
import json

import pytest

from avaliacao.conjuntos import carregar
from avaliacao.metricas_resposta import agregar, metricas_caso
from avaliacao.rodar_avaliacao import rodar, rodar_e_registrar


class MotorQueFalhaNo2:
    nome, versao = "agentes", "x"

    def __init__(self, base):
        self.base, self.n = base, 0

    @property
    def publicar(self):
        return self.base.publicar

    @publicar.setter
    def publicar(self, f):
        self.base.publicar = f

    def responder(self, pergunta, tarefa_id=None, documento=None):
        self.n += 1
        if self.n == 2:
            raise RuntimeError("429 Too Many Requests")
        return self.base.responder(pergunta, tarefa_id=tarefa_id)

    def etapas(self, r):
        return self.base.etapas(r)


@pytest.mark.mlflow
@pytest.mark.parametrize("nome", ["agentes", "v36"])
def test_rodar_registra_no_mlflow(nome, mlflow_local, motores_falsos, tmp_path):
    run_id = rodar_e_registrar(motores_falsos[nome], carregar("demo")[:3], saida=tmp_path / "r.json", conjunto="demo")
    run = mlflow_local.get_run(run_id)
    assert run.data.params["motor"] == nome and "taxa_fonte_esperada" in run.data.metrics
    assert run.data.params["conjunto"] == "demo" and len(run.data.params["conjunto_sha256"]) == 64
    assert mlflow_local.get_experiment(run.info.experiment_id).name == "lexai-avaliacao-motor"
    saida = json.loads((tmp_path / "r.json").read_text())
    assert saida["run_id"] == run_id and saida["conjunto"] == "demo" and saida["agregado"]["n"] == 3


def test_falha_num_caso_nao_para(motores_falsos):
    casos = carregar("demo")[:3]
    a = agregar([metricas_caso(c, r) for c, r in zip(casos, rodar(MotorQueFalhaNo2(motores_falsos["agentes"]), casos),
                                                     strict=True)])
    assert a["n"] == 3 and a["n_falhas"] == 1


def test_cache_reaproveita_a_resposta(motores_falsos, tmp_path):
    casos = carregar("demo")[:2]
    m = motores_falsos["v36"]
    rodar(m, casos, cache=tmp_path)
    antes = len(m.servico.perguntas_recebidas)
    respostas = rodar(m, casos, cache=tmp_path)
    assert len(m.servico.perguntas_recebidas) == antes and all(r.erro is None for r in respostas)


def test_nli_medido_pelo_avaliador_nos_dois_motores(motores_falsos):
    from tests.agentes.fakes import VerificadorFalso

    for nome in ("agentes", "v36"):
        r = rodar(motores_falsos[nome], carregar("demo")[:1], verificador=VerificadorFalso())[0]
        assert r.nli == pytest.approx(0.95)


def test_gravadas_acha_respostas_de_outra_versao_do_motor(motores_falsos, tmp_path):
    """--gravadas relê o que uma rodada real gravou: o motor que lê é outro (o dublê), com outra versão."""
    from avaliacao.dubles import motores_gravados

    casos = carregar("demo")[:2]
    rodar(motores_falsos["v36"], casos, cache=tmp_path)  # a rodada "real"
    respostas = rodar(motores_gravados()["v36"], casos, cache=tmp_path, so_gravadas=True)
    assert [r.erro for r in respostas] == [None, None]
    assert respostas[0].eventos and respostas[0].caso_id == casos[0].id


class MotorComTrechoLongo:
    """Publica a frase com o trecho cortado em 600 caracteres, como o orquestrador faz para a tela."""
    nome, versao = "agentes", "x"
    publicar = None

    def __init__(self, inteiro):
        self.inteiro = inteiro

    def responder(self, pergunta, tarefa_id=None, documento=None):
        from types import SimpleNamespace

        from contratos import Frase

        self.publicar(Frase(ordem=0, texto="A empresa tem até 10 dias [Fonte 1].", trecho_id="t1",
                            fonte="CLT, Art. 477", trecho_texto=self.inteiro[:600]))
        trecho = SimpleNamespace(id="t1", texto=self.inteiro)
        return SimpleNamespace(evidencias=SimpleNamespace(trechos=[trecho]))

    def etapas(self, r):
        return []


def test_avaliacao_mede_contra_o_trecho_inteiro():
    """O evento leva só 600 caracteres do trecho; números e NLI têm de ser conferidos contra o trecho inteiro."""
    from avaliacao.rodar_avaliacao import _responder

    inteiro = "Art. 477. " + "x" * 700 + " § 6º O pagamento deverá ser efetuado até dez dias contados do término."
    r = _responder(MotorComTrechoLongo(inteiro), carregar("demo")[0], verificador=None)
    assert r.erro is None
    assert [e["trecho_texto"] for e in r.eventos if e["tipo"] == "frase"] == [inteiro]
