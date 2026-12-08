"""Deriva sobre o resumo numérico das respostas (linhas modelo='resposta' do monitoramento)."""
import pytest

from treino import deriva


def _resposta(i, latencia=1000.0, taxa=0.9, sem_fonte=False):
    return dict(modelo="resposta", tarefa=f"t{i}", versao="b1", motor="agentes", latencia_ms=latencia, tokens_saida=200,
                taxa_liberacao=taxa, guardas_acionadas=1, sem_fonte=sem_fonte, nli_media=0.9, frases_geradas=3)


def test_agregar_respostas_so_resposta_e_so_as_colunas():
    linhas = [_resposta(1, sem_fonte=True), dict(modelo="classificador_tipo_fase", tarefa="x", confianca=0.9)]
    out = deriva.agregar_respostas(linhas)
    assert len(out) == 1 and set(out[0]) == set(deriva.COLUNAS_RESPOSTA)
    assert out[0]["sem_fonte"] == 1 and isinstance(out[0]["sem_fonte"], int)


def test_sem_referencia_nao_alerta(tmp_path, monkeypatch):
    monkeypatch.setattr(deriva, "REFERENCIA_RESPOSTAS", tmp_path / "nao_existe.csv")
    assert deriva.relatorio([_resposta(i) for i in range(30)], destino=tmp_path)["respostas"] == {"sem_referencia": True}


def _referencia(tmp_path, monkeypatch, n=40):
    import pandas as pd

    ref = pd.DataFrame(deriva.agregar_respostas([_resposta(i, latencia=1000.0 + i, taxa=0.85 + (i % 5) / 50)
                                                 for i in range(n)]))
    caminho = tmp_path / "referencia_respostas.csv"
    ref.to_csv(caminho, index=False)
    monkeypatch.setattr(deriva, "REFERENCIA_RESPOSTAS", caminho)


def test_poucas_respostas_nao_testa(tmp_path, monkeypatch):
    _referencia(tmp_path, monkeypatch)
    r = deriva.relatorio_respostas([_resposta(i) for i in range(5)], destino=tmp_path)
    assert r["respostas_atuais"] == 5 and "aviso" in r and not r.get("alertas")


def test_respostas_mais_lentas_e_sem_fonte_alertam(tmp_path, monkeypatch):
    pytest.importorskip("evidently")
    _referencia(tmp_path, monkeypatch)
    atual = [_resposta(i, latencia=9000.0 + 10 * i, taxa=0.2, sem_fonte=True) for i in range(40)]
    r = deriva.relatorio_respostas(atual, destino=tmp_path)
    assert r["colunas"]["latencia_ms"]["deriva"] is True
    assert any("sem fonte" in a for a in r["alertas"])
