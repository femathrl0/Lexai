"""A busca complementar do v3.6 (2ª passada) lê o corpus unificado em uso, nunca as tabelas antigas lex_*."""
import re

from worker.evidencia import guardas as g
from worker.evidencia.complementar import fontes_validador
from worker.evidencia.complementar_corpus_unico import BuscaComplementarCorpusUnico

LINHAS = {  # id -> (tipo_fonte, referencia, texto)
    "lei:a71": ("lei", "CLT, Art. 71", "Art. 71. Em qualquer trabalho contínuo, cuja duração exceda de 6 horas..."),
    "lei:a477": ("lei", "CLT, Art. 477", "Art. 477. Na extinção do contrato de trabalho..."),
    "lei:cf7": ("lei", "Constituição Federal, Art. 7º", "Art. 7º São direitos dos trabalhadores urbanos e rurais..."),
    "lei:f15": ("lei", "Lei 8.036/1990 (FGTS), Art. 15", "Art. 15. Os empregadores ficam obrigados a depositar..."),
    "lei:f18": ("lei", "Lei 8.036/1990 (FGTS), Art. 18", "Art. 18. Ocorrendo rescisão do contrato de trabalho..."),
    "lei:p1": ("lei", "lei-10101-2000, Art. 1", "Art. 1º Esta Lei regula a participação nos lucros..."),
    "jur:tst-sum-437": ("sumula", "Súmula 437 do TST", "INTERVALO INTRAJORNADA PARA REPOUSO E ALIMENTAÇÃO..."),
    "jur:tst-sum-43": ("sumula", "Súmula 43 do TST", "TRANSFERÊNCIA..."),
}


class ConexaoFalsa:
    def __init__(self):
        self.sql: list[str] = []

    def execute(self, sql, params=()):
        self.sql.append(sql)
        return _Cursor(self._responder(sql, params))

    def _responder(self, sql, params):
        if "ORDER BY embedding" in sql:
            return [(sorted(params[0])[-1],)]  # o "mais próximo" é o último id da lista
        if "AND id = %s" in sql:
            t, ref, texto = LINHAS[params[0]]
            return [(params[0], ref, texto)]
        if "tipo_fonte = 'lei'" in sql:
            return [(i, ref) for i, (t, ref, _) in LINHAS.items() if t == "lei"]
        if "tipo_fonte = %s" in sql:
            tipo, padrao = params
            # Semântica do Postgres: \b é backspace e \y é a fronteira de palavra (o re do Python faz o contrário)
            padrao = padrao.replace("\\b", "\x08").replace("\\y", "\\b")
            return [(i,) for i, (t, ref, _) in LINHAS.items() if t == tipo and re.search(padrao, ref, re.I)]
        raise AssertionError(sql)


class _Cursor:
    def __init__(self, linhas):
        self.linhas = linhas

    def fetchall(self):
        return self.linhas

    def fetchone(self):
        return self.linhas[0] if self.linhas else None


class RecuperadorFalso:
    def __init__(self):
        self.conexao = ConexaoFalsa()

    def vetor(self, pergunta):
        return [0.1, 0.2]


def _busca():
    return BuscaComplementarCorpusUnico(RecuperadorFalso())


FALTANTES = [dict(tipo="codigo", codigo="CLT", artigo="71", rotulo="art. 71 da CLT"),
             dict(tipo="lei", numero="8036", rotulo="Lei 8036"),
             dict(tipo="sumula", numero="437", rotulo="Súmula 437 do TST")]


def test_nenhuma_consulta_em_lex():
    b = _busca()
    saida = b.buscar("intervalo de 8 horas", FALTANTES, limite=3)
    assert all(fonte is not None for _, fonte in saida)
    assert b.r.conexao.sql and not any("lex_" in s for s in b.r.conexao.sql)
    assert all("corpus_juridico" in s and "estado = 'em_uso'" in s for s in b.r.conexao.sql)


def test_artigo_de_codigo_e_reconhecido_pelas_guardas():
    fonte = dict(_busca().buscar("p", FALTANTES[:1])[0][1])
    assert fonte["unidade"] == "lei:a71" and fonte["artigo_ref"] == "Art. 71"
    assert g._artigo_de_codigo_nas_fontes("CLT", "71", fontes_validador([fonte]))


def test_artigo_da_constituicao():
    unidade = _busca().artigo_de_codigo("CF", "7")
    assert unidade["unidade"] == "lei:cf7"


def test_codigo_fora_do_corpus():
    assert _busca().artigo_de_codigo("CPC", "1") is None


def test_lei_pelo_numero_e_artigo_mais_proximo():
    fonte = _busca().buscar("saque do FGTS", FALTANTES[1:2])[0][1]
    assert fonte["unidade"] == "lei:f18"
    assert g._norma_nas_fontes("lei", "8036", fontes_validador([fonte]))


def test_lei_com_referencia_no_formato_de_arquivo():
    assert _busca().artigo_de_lei("10101", "PLR")["unidade"] == "lei:p1"


def test_sumula_pelo_numero_exato():
    fonte = _busca().buscar("p", FALTANTES[2:])[0][1]
    assert fonte["unidade"] == "jur:tst-sum-437" and fonte["nome_citacao"] == "Súmula 437 do TST"
    assert g._norma_nas_fontes("sumula", "437", fontes_validador([fonte]))


def test_norma_inexistente_volta_none():
    b = _busca()
    assert b.precedente("sumula", "999") is None and b.artigo_de_lei("1234", "x") is None
