"""Cache semântico da busca (worker/evidencia/cache_semantico.py): só perguntas sobre a lei, nunca documento da pessoa,
e cada entrada some com a tarefa e com o dono que a criaram."""
import time

import fakeredis
import numpy as np
import pytest

from comum import cache_semantico as chaves
from contratos import TrechoEvidencia
from worker.evidencia import cache_semantico as cs


def _v(*componentes):
    v = np.zeros(8, dtype=np.float32)
    for i, x in componentes:
        v[i] = x
    return v / np.linalg.norm(v)


VETORES = {
    "Tenho direito a hora extra?": _v((0, 1.0)),
    "Eu tenho direito a horas extras?": _v((0, 1.0), (1, 0.05)),       # quase igual
    "Doméstica tem direito a hora extra?": _v((0, 1.0), (1, 0.04)),    # quase igual, outro regime
    "Como funcionam as férias?": _v((2, 1.0)),
    "Fui demitido sem justa causa, recebo a multa do FGTS?": _v((3, 1.0)),
    "Fui demitido por justa causa, recebo a multa do FGTS?": _v((3, 1.0), (4, 0.02)),
}


class EncoderFalso:
    def encode(self, textos, **_):
        return np.stack([VETORES[t] for t in textos])


class BuscadorFalso:
    versao = "corpus_juridico:v-teste"

    def __init__(self):
        self.encoder = EncoderFalso()
        self.buscas = 0

    def buscar(self, consulta, por_fonte=3):
        self.buscas += 1
        return [TrechoEvidencia(id=f"clt:59:{self.buscas}", indice="corpus_juridico", tipo_fonte="lei",
                                texto="Art. 59. A duração diária do trabalho poderá ser acrescida de horas extras…",
                                fonte="CLT, Art. 59", versao=self.versao, nota_reranker=0.91)]


@pytest.fixture
def ligado(monkeypatch):
    monkeypatch.setenv("LEXAI_CACHE_SEMANTICO", "1")


@pytest.fixture
def r():
    return fakeredis.FakeRedis()


def _perguntar(r, buscador, pergunta, tarefa, dono="ana"):
    with cs.para_tarefa(r, tarefa, dono) as ctx:
        trechos = buscador.buscar(pergunta)
    return trechos, ctx


# --- assinatura -----------------------------------------------------------------------------------------------------
def test_assinatura_separa_regimes_e_numeros():
    assert cs.assinatura("Doméstica tem direito a hora extra?") != cs.assinatura("Tenho direito a hora extra?")
    assert cs.assinatura("Fui demitido sem justa causa") == "sem_justa_causa"
    assert cs.assinatura("Fui demitido por justa causa") == "justa_causa"
    assert cs.assinatura("Trabalho 6 horas, tenho intervalo?") != cs.assinatura("Trabalho 8 horas, tenho intervalo?")
    assert "bancario" not in cs.assinatura("Como funciona o banco de horas?")
    assert cs.assinatura("Tenho direito a hora extra?") == cs.assinatura("Eu tenho direito a horas extras?")
    # paráfrases que a calibração do lex_clt.ai (10/12) achou com assinaturas diferentes
    assert cs.assinatura("Quando o 13º salário deve ser pago?") == cs.assinatura("Qual o prazo para pagar o décimo terceiro?")
    assert cs.assinatura("Posso ser demitido nas férias?") == cs.assinatura("A empresa pode me demitir nas férias?")
    assert "pedido_demissao" in cs.assinatura("Eu me demiti, recebo multa do FGTS?")
    assert "40%" in cs.assinatura("A multa é de 40% do FGTS?")


# --- acerto e erro --------------------------------------------------------------------------------------------------
def test_pergunta_parecida_reaproveita_as_fontes(ligado, r):
    b = cs.BuscadorComCache(BuscadorFalso())
    primeira, ctx1 = _perguntar(r, b, "Tenho direito a hora extra?", "t1")
    segunda, ctx2 = _perguntar(r, b, "Eu tenho direito a horas extras?", "t2", dono="rafael")  # outra pessoa
    assert b.buscas == 1
    assert segunda == primeira and isinstance(segunda[0], TrechoEvidencia)
    assert ctx1.buscas[0]["acerto"] is False and ctx2.buscas[0]["acerto"] is True
    assert ctx2.buscas[0]["similaridade"] >= cs.LIMIAR


@pytest.mark.parametrize("a,b", [
    ("Tenho direito a hora extra?", "Doméstica tem direito a hora extra?"),
    ("Fui demitido sem justa causa, recebo a multa do FGTS?", "Fui demitido por justa causa, recebo a multa do FGTS?"),
    ("Tenho direito a hora extra?", "Como funcionam as férias?"),
])
def test_regime_ou_assunto_diferente_faz_a_busca(ligado, r, a, b):
    buscador = cs.BuscadorComCache(BuscadorFalso())
    _perguntar(r, buscador, a, "t1")
    _perguntar(r, buscador, b, "t2")
    assert buscador.buscas == 2


def test_outra_versao_do_indice_nao_usa_o_cache(ligado, r):
    antigo, novo = BuscadorFalso(), BuscadorFalso()
    novo.versao = "corpus_juridico:v-nova"
    _perguntar(r, cs.BuscadorComCache(antigo), "Tenho direito a hora extra?", "t1")
    _perguntar(r, cs.BuscadorComCache(novo), "Tenho direito a hora extra?", "t2")
    assert novo.buscas == 1


# --- só perguntas sobre a lei -------------------------------------------------------------------------------------
def test_sem_contexto_nao_le_nem_grava(ligado, r):
    """Pergunta com documento, análise de documento, avaliação e CLI: sem `para_tarefa`, é a busca de sempre."""
    b = cs.BuscadorComCache(BuscadorFalso())
    b.buscar("Tenho direito a hora extra?")
    b.buscar("Tenho direito a hora extra?")
    assert b.buscas == 2 and not list(r.scan_iter(match="cache_semantico:*"))


def test_desligado_por_padrao(monkeypatch, r):
    monkeypatch.delenv("LEXAI_CACHE_SEMANTICO", raising=False)
    with cs.para_tarefa(r, "t1", "ana") as ctx:
        assert ctx is None and cs.contexto_atual() is None


def test_pergunta_com_documento_nao_abre_o_cache(ligado, monkeypatch):
    from worker import pipelines, trechos_usuario

    vistos = []

    class MotorFalso:
        nome, versao = "v36", "teste"  # "agentes" pediria o estado do Orquestrador ao monitoramento
        publicar = staticmethod(lambda e: None)

        def responder(self, pergunta, tarefa_id=None, documento=None):
            vistos.append(cs.contexto_atual())

        def etapas(self, resultado):
            return []

    monkeypatch.setattr(trechos_usuario, "ler", lambda *a: None)
    monkeypatch.setattr(pipelines, "registrar_rastro", lambda *a, **k: None)
    r = fakeredis.FakeRedis()
    pipelines.responder_pergunta("t1", "ana", "O que diz a sentença?", "doc1", redis=r, motor=MotorFalso())
    pipelines.responder_pergunta("t2", "ana", "Tenho direito a hora extra?", None, redis=r, motor=MotorFalso())
    assert vistos[0] is None                       # com documento: nada de cache
    assert vistos[1] is not None and vistos[1].tarefa_id == "t2" and vistos[1].dono == "ana"


def test_trechos_guardados_sao_so_os_da_busca(ligado, r):
    """O cache guarda o que o buscador devolve; os trechos do documento são juntados pela Pesquisa depois."""
    b = cs.BuscadorComCache(BuscadorFalso())
    _perguntar(r, b, "Tenho direito a hora extra?", "t1")
    entrada = next(r.scan_iter(match="cache_semantico:entrada:*"))
    assert b"documento_usuario" not in r.hget(entrada, "valor")
    assert b"hora extra" not in b"".join(v for v in r.hgetall(entrada).values())  # nem o texto da pergunta


# --- privacidade ----------------------------------------------------------------------------------------------------
def test_nao_grava_para_tarefa_apagada_e_respeita_o_prazo(ligado, r):
    b = cs.BuscadorComCache(BuscadorFalso())
    r.set("apagada:t1", "1")
    _perguntar(r, b, "Tenho direito a hora extra?", "t1")
    assert not list(r.scan_iter(match="cache_semantico:entrada:t1:*"))
    r.set("privacidade:t2", str(int(time.time()) + 600))
    _perguntar(r, b, "Tenho direito a hora extra?", "t2")
    entrada = next(r.scan_iter(match="cache_semantico:entrada:t2:*"))
    assert 0 < r.ttl(entrada) <= 600


def test_apagar_tarefa_e_dono(ligado, r):
    b = cs.BuscadorComCache(BuscadorFalso())
    _perguntar(r, b, "Tenho direito a hora extra?", "t1", dono="ana")
    _perguntar(r, b, "Como funcionam as férias?", "t2", dono="ana")
    _perguntar(r, b, "Doméstica tem direito a hora extra?", "t3", dono="rafael")
    assert chaves.apagar_tarefa(r, "t1", "ana") == 1
    assert chaves.apagar_dono(r, "ana") == 1
    restantes = [k.decode() for k in r.scan_iter(match="cache_semantico:entrada:*")]
    assert len(restantes) == 1 and restantes[0].startswith("cache_semantico:entrada:t3:")
    # a entrada apagada não é mais servida a ninguém
    buscas = b.buscas
    _perguntar(r, b, "Tenho direito a hora extra?", "t4", dono="rafael")
    assert b.buscas == buscas + 1


def test_nova_busca_na_mesma_tarefa_nao_sobrescreve_a_anterior(ligado, r):
    """A Validação pode pedir nova busca, com a consulta reformulada, na mesma tarefa. Cada busca é uma entrada:
    se a 2ª sobrescrevesse a 1ª, o grupo sem regime passaria a apontar para as fontes da doméstica."""
    b = cs.BuscadorComCache(BuscadorFalso())
    with cs.para_tarefa(r, "t1", "ana"):
        b.buscar("Tenho direito a hora extra?")          # clt:59:1, assinatura vazia
        b.buscar("Doméstica tem direito a hora extra?")  # clt:59:2, assinatura "domestico"
    geral, _ = _perguntar(r, b, "Eu tenho direito a horas extras?", "t2", dono="rafael")
    domestica, _ = _perguntar(r, b, "Doméstica tem direito a hora extra?", "t3", dono="rafael")
    assert b.buscas == 2
    assert geral[0].id == "clt:59:1" and domestica[0].id == "clt:59:2"
    assert chaves.apagar_tarefa(r, "t1", "ana") == 2


def test_limite_por_grupo(ligado, r, monkeypatch):
    monkeypatch.setattr(cs, "MAX_POR_GRUPO", 2)
    for t in ("t1", "t2", "t3"):
        with cs.para_tarefa(r, t, "ana") as ctx:
            cs.guardar(ctx, VETORES["Tenho direito a hora extra?"], "x", "imp", [])
    grupo = next(r.scan_iter(match="cache_semantico:grupo:*"))
    assert r.zcard(grupo) == 2 and not list(r.scan_iter(match="cache_semantico:entrada:t1:*"))


def test_redis_com_erro_cai_na_busca_de_sempre(ligado, r, monkeypatch):
    b = cs.BuscadorComCache(BuscadorFalso())

    def quebrado(*a, **k):
        raise ConnectionError("redis fora")

    monkeypatch.setattr(cs, "procurar", quebrado)
    trechos, _ = _perguntar(r, b, "Tenho direito a hora extra?", "t1")
    assert b.buscas == 1 and trechos


# --- motor v36 ------------------------------------------------------------------------------------------------------
class RecuperadorFalso:
    def __init__(self):
        self.buscas = 0
        self.conexao = "conexao"

    def vetor(self, pergunta):
        return VETORES[pergunta]

    def buscar(self, pergunta, config=None):
        self.buscas += 1
        u = dict(fonte="legislacao", unidade="clt:59", texto="Art. 59. …", escore=0.9, posicao_chunk=1,
                 metadata=dict(artigo_ref="Art. 59", caminho_relativo="clt.md"), chunks=[dict(texto="pesado")])
        return [u], dict(segundos=20.0, pergunta_busca=pergunta)


def test_recuperador_v36(ligado, r):
    from worker.evidencia.recuperador import Configuracao

    rec = RecuperadorFalso()
    proxy = cs.RecuperadorComCache(rec, versao_base=lambda: ("v1",))
    with cs.para_tarefa(r, "t1", "ana"):
        primeira, d1 = proxy.buscar("Tenho direito a hora extra?", Configuracao())
    with cs.para_tarefa(r, "t2", "rafael"):
        segunda, d2 = proxy.buscar("Eu tenho direito a horas extras?", Configuracao())
    assert rec.buscas == 1 and d1["cache"]["acerto"] is False and d2["cache"]["acerto"] is True
    assert segunda[0]["unidade"] == "clt:59" and "chunks" not in segunda[0] and "segundos" in d2
    assert proxy.conexao == "conexao"  # o resto passa ao recuperador
    assert primeira[0]["metadata"] == segunda[0]["metadata"]
