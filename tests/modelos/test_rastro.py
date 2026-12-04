"""Rastro numérico de cada resposta: um item por agente (motor B) ou etapa (motor A), sem texto do usuário."""
import json

import pytest

from worker.modelos.rastro import (
    TextoLivreNoRastro,
    checar_sem_texto,
    etapas_motor_a,
    etapas_motor_b,
    resumo_resposta,
)


def test_motor_b_um_span_por_agente(estado_fake):
    etapas = etapas_motor_b(estado_fake.para_registro())
    assert [e.nome for e in etapas] == ["triagem", "pesquisa", "analise", "comunicacao", "validacao", "analise",
                                        "comunicacao", "validacao"]
    assert etapas[-1].atributos["n_aprovadas"] == 2 and etapas[-1].atributos["p_sustenta_min"] == 0.61


def test_atributos_por_agente(estado_fake):
    t, p, a, c, v = etapas_motor_b(estado_fake.para_registro())[:5]
    assert t.atributos == dict(acao="responder", sinais="dados_pessoais", n_sinais=1)
    assert p.atributos == dict(n_trechos=3, n_do_documento=0, nota_max=0.9, nota_media=pytest.approx(0.7),
                               buscador="pgvector:abc123")
    assert a.atributos["n_frases"] == 3 and a.atributos["llm_tokens_saida"] == 120 and a.atributos["modelo"] == "qwen3:8b"
    assert c.atributos["legibilidade_depois"] == 58.9 and c.atributos["llm_tokens_saida"] == 110
    assert v.atributos["devolucao"] is True and v.atributos["devolver_para"] == "analise"
    assert a.ms == 70000.0


def test_nenhum_texto_do_usuario_no_rastro(estado_fake):
    textos = {estado_fake.pergunta, "[NOME]", "prazo pagamento verbas rescisórias",
              *(f["texto"] for m in estado_fake.rastro.mensagens for f in m.dados.get("frases", []))}
    serial = json.dumps([e.atributos for e in etapas_motor_b(estado_fake.para_registro())], ensure_ascii=False)
    assert not any(t in serial for t in textos)


def test_texto_livre_e_recusado():
    with pytest.raises(TextoLivreNoRastro):
        checar_sem_texto({"acao": "meu CPF é 123.456.789-00"})
    with pytest.raises(TextoLivreNoRastro):
        checar_sem_texto({"pergunta": "x"})


def test_identificadores_passam():
    checar_sem_texto({"modelo": "qwen3:8b", "prompt": "analise/v2", "buscador": "pgvector:abc123", "n": 3, "ok": True})


def test_motor_a_erro_vira_booleano():
    reg = dict(versao="v3.6", status="ok", acao="responder", fontes=["a"], segundos=3.2,
               etapas=[dict(etapa="escolha", erro="Traceback: texto do modelo...")])
    assert etapas_motor_a(reg)[0].atributos["erro"] is True


def test_motor_a_etapas_e_servico():
    reg = dict(versao="v3.6", status="aprovada", acao="responder", fontes=["clt:477", "clt:487"], segundos=12.5,
               pergunta_sha256="f" * 64,
               etapas=[dict(etapa="escolha", modelo="qwen3:8b", escolhidas=[1, 2, 3], prompt_tokens=800, tokens_cache=600),
                       dict(etapa="redacao", modelo="qwen3:8b", motivo=None, codigos=["sem_marcacao_fonte"],
                            prefixo_sha256="ab", prompt_tokens=1500, tokens_cache=None)])
    etapas = etapas_motor_a(reg)
    assert [e.nome for e in etapas] == ["escolha", "redacao", "servico"]
    assert etapas[0].atributos == dict(etapa="escolha", modelo="qwen3:8b", prompt_tokens=800, tokens_cache=600,
                                       n_escolhidas=3, erro=False)
    assert etapas[1].atributos["n_codigos"] == 1 and "tokens_cache" not in etapas[1].atributos
    assert etapas[2].atributos == dict(status="aprovada", acao="responder", n_fontes=2) and etapas[2].ms == 12500.0


def test_resumo(estado_fake):
    r = resumo_resposta(etapas_motor_b(estado_fake.para_registro()), motor="agentes", versao="b1")
    assert r["frases_liberadas"] == 2 and r["taxa_liberacao"] == pytest.approx(2 / 3) and r["sem_fonte"] is False
    assert r["motor"] == "agentes" and r["versao"] == "b1"
    assert r["latencia_ms"] == pytest.approx(3.1 + 812 + 70000 + 43000 + 500 + 65000 + 40000 + 450)
    assert r["tokens_entrada"] == 3600 and r["tokens_saida"] == 460
    assert r["devolucoes"] == 1 and r["guardas_acionadas"] == 1 + 1 + 1
    assert r["nli_media"] == pytest.approx((0.95 + 0.61) / 2)


def test_resumo_sem_fonte_quando_nada_liberado():
    from worker.modelos.rastro import Etapa
    etapas = [Etapa("triagem", 1.0, dict(acao="responder", sinais="", n_sinais=0)),
              Etapa("validacao", 1.0, dict(n_aprovadas=0, n_reprovadas=2, devolucao=False))]
    r = resumo_resposta(etapas, motor="agentes", versao="b1")
    assert r["sem_fonte"] is True and r["taxa_liberacao"] == 0.0 and r["nli_media"] is None


def test_resumo_motor_a():
    reg = dict(versao="v3.6", status="aprovada", acao="responder", fontes=[], segundos=2.0,
               etapas=[dict(etapa="redacao", modelo="m", codigos=["a", "b"], prompt_tokens=10)])
    r = resumo_resposta(etapas_motor_a(reg), motor="v36", versao="v3.6")
    assert r["sem_fonte"] is True and r["guardas_acionadas"] == 2 and r["tokens_entrada"] == 10


def test_fluxo_real_dos_agentes_passa_no_filtro_sem_vazar():
    from tests.agentes.fakes import sistema
    from tests.agentes.test_fluxo import BOA

    orq, _, _ = sistema([BOA])
    pergunta = "Sou Maria, CPF 123.456.789-09, quanto tempo a empresa tem para pagar a rescisão?"
    estado = orq.responder(pergunta)
    etapas = etapas_motor_b(estado.para_registro())
    assert [e.nome for e in etapas] == ["triagem", "pesquisa", "analise", "comunicacao", "validacao"]
    serial = json.dumps([e.atributos for e in etapas], ensure_ascii=False)
    assert "123.456" not in serial and "Maria" not in serial and BOA[0]["texto"] not in serial
