"""v3.6 sobre o corpus unificado, com Postgres de verdade (Tarefa 23, no M4, depois da promoção do corpus).

    uv run pytest tests/integracao/test_v36_corpus_unico.py -m integracao -v
"""
import os

import pytest

pytestmark = pytest.mark.integracao


@pytest.fixture(scope="module")
def recuperador():
    psycopg = pytest.importorskip("psycopg")
    from pgvector.psycopg import register_vector
    from sentence_transformers import SentenceTransformer

    from worker.evidencia.corpus_unico import RecuperadorCorpusUnico
    from worker.modelos.registro import em_uso

    url = os.environ["DATABASE_URL"].replace("+psycopg", "")
    conexao = psycopg.connect(url, autocommit=True)
    register_vector(conexao)
    if not conexao.execute("SELECT count(*) FROM corpus_juridico WHERE estado = 'em_uso'").fetchone()[0]:
        pytest.skip("corpus_juridico sem versão em uso: promova pelo DAG lexai_corpus (Tarefa 24)")
    emb = em_uso()["embeddings"]
    yield RecuperadorCorpusUnico(conexao, encoder=SentenceTransformer(emb.repo, revision=emb.revisao))
    conexao.close()


def test_complementar_acha_artigo_lei_e_sumula_em_uso(recuperador):
    from worker.evidencia.complementar_corpus_unico import BuscaComplementarCorpusUnico

    faltantes = [dict(tipo="codigo", codigo="CLT", artigo="71", rotulo="art. 71 da CLT"),
                 dict(tipo="lei", numero="8036", rotulo="Lei 8036"),
                 dict(tipo="sumula", numero="437", rotulo="Súmula 437 do TST")]
    saida = BuscaComplementarCorpusUnico(recuperador).buscar("intervalo e FGTS", faltantes, limite=3)
    assert all(fonte is not None for _, fonte in saida)


def test_ferramenta_do_v36_roda_sobre_o_corpus_unico(recuperador):
    from worker.evidencia.busca_ferramenta import ExecutorFerramentas
    from worker.evidencia.complementar_corpus_unico import BuscaComplementarCorpusUnico
    from worker.evidencia.recuperador import Configuracao

    executor = ExecutorFerramentas(recuperador, Configuracao(),
                                   busca_complementar=BuscaComplementarCorpusUnico(recuperador))
    assert executor.complementar.__class__.__name__ == "BuscaComplementarCorpusUnico"
