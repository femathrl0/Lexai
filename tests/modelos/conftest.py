import pytest

from contratos.agentes import EstadoTarefa

FRASES_1 = [dict(ordem=0, texto="O empregador paga as verbas em até dez dias.", trecho_id="lei:477"),
            dict(ordem=1, texto="O aviso prévio é de trinta dias.", trecho_id="lei:487"),
            dict(ordem=2, texto="O prazo é de vinte dias.", trecho_id="lei:477")]
FRASES_2 = [FRASES_1[0], FRASES_1[1], dict(ordem=2, texto="A multa é de um salário.", trecho_id=None)]
USO = dict(prompt_tokens=900, tokens_saida=120, duracao_ms=9000.0, carga_ms=0.0, tentativas=1, falhas_esquema=0)


def _analise(frases):
    return dict(prompt="analise/v2", prompt_sha256="ab12cd34ef56", modelo="qwen3:8b", frases=frases, llm=USO)


def _comunicacao(frases):
    return dict(prompt="comunicacao/v1", legibilidade_antes=41.2, legibilidade_depois=58.9,
                termos_glossario=["aviso prévio"], frases=frases, llm=dict(USO, tokens_saida=110))


def _validacao(julgamento):
    return dict(julgamento=julgamento, limiar_sustenta=0.55, verificador="nli-teste")


@pytest.fixture
def estado_fake():
    """Uma resposta do motor B com uma devolução da Validação, e uma pergunta com CPF."""
    e = EstadoTarefa(tarefa_id="t1", pergunta="Sou Maria, CPF 123.456.789-09, quanto tempo a empresa tem para pagar?")
    r = e.rastro
    r.registrar("triagem", "orquestrador", "resultado", "ação responder", ms=3.1,
                dados=dict(acao="responder", sinais=["dados_pessoais"],
                           pergunta_sanitizada="Sou [NOME], CPF [CPF], quanto tempo a empresa tem para pagar?"))
    r.registrar("pesquisa", "orquestrador", "resultado", "2 trechos", ms=812.0,
                dados=dict(consulta="prazo pagamento verbas rescisórias", termos_acrescentados=[],
                           buscador="pgvector:abc123", do_documento=0,
                           trechos=[dict(id="lei:477", fonte="CLT, Art. 477", nota=0.9),
                                    dict(id="lei:487", fonte="CLT, Art. 487", nota=None),
                                    dict(id="lei:478", fonte="CLT, Art. 478", nota=0.5)]))
    r.registrar("analise", "orquestrador", "resultado", "3 frases", ms=70000.0, dados=_analise(FRASES_1))
    r.registrar("comunicacao", "orquestrador", "resultado", "adaptou", ms=43000.0, dados=_comunicacao(FRASES_1))
    r.registrar("validacao", "analise", "devolucao", "devolve", ms=500.0, dados=_validacao([
        dict(ordem=0, aprovada=True, motivo="", nli=dict(sustenta=0.95), trecho="lei:477"),
        dict(ordem=1, aprovada=True, motivo="", nli=dict(sustenta=0.8), trecho="lei:487"),
        dict(ordem=2, aprovada=False, motivo="número diverge", nli=dict(sustenta=0.2), trecho="lei:477")]))
    r.registrar("analise", "orquestrador", "resultado", "3 frases", ms=65000.0, dados=_analise(FRASES_2))
    r.registrar("comunicacao", "orquestrador", "resultado", "adaptou", ms=40000.0, dados=_comunicacao(FRASES_2))
    r.registrar("validacao", "orquestrador", "resultado", "liberou 2", ms=450.0, dados=_validacao([
        dict(ordem=0, aprovada=True, motivo="", nli=dict(sustenta=0.95), trecho="lei:477"),
        dict(ordem=1, aprovada=True, motivo="", nli=dict(sustenta=0.61), trecho="lei:487"),
        dict(ordem=2, aprovada=False, motivo="sem trecho", nli=None, trecho=None)]))
    return e
