"""Decisões dos DAGs como funções puras: testáveis sem o Airflow."""
import json

from orquestracao import avisos
from orquestracao.decisoes import corpus_pode_seguir, precisa_promover, prompts_sha256, resumo_para_aprovacao

RESULTADOS = {
    "agentes": {"demo.taxa_fonte_esperada": 0.82, "demo.fidelidade_nli": 0.91, "regressao.erros_graves": 0,
                "demo.recusas_erradas_armadilha": 0, "demo.latencia_p50": 95.0, "demo.tokens_por_resposta": 410},
    "v36": {"demo.taxa_fonte_esperada": 0.9, "demo.fidelidade_nli": 0.88, "regressao.erros_graves": 0,
            "demo.recusas_erradas_armadilha": 0, "demo.latencia_p50": 70.0, "demo.tokens_por_resposta": None},
}
DECISAO = {"vencedor": "v36", "desvio": False, "motivo": "v36 vence por fonte esperada (0.900 contra 0.820)",
           "vetos": {}, "ranking": ["v36", "agentes"], "run_id": "abc123"}


def test_corpus_pode_seguir():
    assert corpus_pode_seguir({"versao": "v2", "aprovada": True}) == (True, "corpus v2 passou na regressão")
    ok, motivo = corpus_pode_seguir({"versao": "v2", "aprovada": False, "recall_candidata": 0.7, "recall_em_uso": 0.8})
    assert not ok and "v2" in motivo and "0.7" in motivo


def test_precisa_promover():
    assert precisa_promover({"vencedor": "agentes", "desvio": False}, "agentes") is False
    assert precisa_promover({"vencedor": "v36", "desvio": False}, "agentes") is True
    assert precisa_promover({"vencedor": "agentes", "desvio": True}, "v36") is False


def test_resumo_para_aprovacao():
    md = resumo_para_aprovacao(DECISAO, RESULTADOS)
    assert "| agentes |" in md and "| v36 |" in md and "**v36**" in md and DECISAO["motivo"] in md
    assert "0.900" in md and "runs:/abc123" in md and "—" in md  # tokens ausentes aparecem como —


def test_resumo_mostra_vetos():
    md = resumo_para_aprovacao({**DECISAO, "vetos": {"agentes": ["regressao.erros_graves=1"]}}, RESULTADOS)
    assert "regressao.erros_graves=1" in md


def test_prompts_sha256_muda_com_o_conteudo(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "v1.md").write_text("um")
    (tmp_path / "b.md").write_text("dois")
    h = prompts_sha256(tmp_path)
    assert h == prompts_sha256(tmp_path) and len(h) == 64
    (tmp_path / "b.md").write_text("dois!")
    assert prompts_sha256(tmp_path) != h
    (tmp_path / "b.md").write_text("dois")
    (tmp_path / "b.md").rename(tmp_path / "c.md")  # mesmo conteúdo, outro nome: outro prompt
    assert prompts_sha256(tmp_path) != h


def test_prompts_do_repositorio():
    assert len(prompts_sha256()) == 64


class _Erro(Exception):
    pass


def _contexto():
    ti = type("TI", (), {"dag_id": "lexai_motor", "task_id": "smoke", "run_id": "manual__1", "try_number": 2})()
    return {"ti": ti, "exception": _Erro("CPF 123.456.789-09 da pessoa na mensagem")}


def test_linha_falha_sem_a_mensagem():
    linha = avisos.linha_falha(_contexto())
    assert {k: linha[k] for k in ("dag_id", "task_id", "run_id", "tentativa", "erro_tipo")} == dict(
        dag_id="lexai_motor", task_id="smoke", run_id="manual__1", tentativa=2, erro_tipo="_Erro")
    assert "quando" in linha and "exception" not in linha and "123.456" not in json.dumps(linha)


def test_ao_falhar_grava_e_so_abre_issue_com_a_variavel(tmp_path, monkeypatch):
    chamadas = []
    monkeypatch.setattr(avisos, "FALHAS", tmp_path / "falhas.jsonl")
    monkeypatch.setattr(avisos.subprocess, "run", lambda args, **kw: chamadas.append(args))
    monkeypatch.delenv("LEXAI_ISSUE_FALHA", raising=False)
    avisos.ao_falhar(_contexto())
    assert json.loads((tmp_path / "falhas.jsonl").read_text())["task_id"] == "smoke" and chamadas == []
    monkeypatch.setenv("LEXAI_ISSUE_FALHA", "1")
    avisos.ao_falhar(_contexto())
    assert chamadas[0][:3] == ["gh", "issue", "create"] and "Airflow: lexai_motor.smoke falhou" in chamadas[0]
    assert "123.456" not in " ".join(chamadas[0])


def test_ao_falhar_nunca_levanta(tmp_path, monkeypatch):
    monkeypatch.setattr(avisos, "FALHAS", tmp_path / "nao" / "existe" / "\0")  # caminho inválido
    avisos.ao_falhar(_contexto())
