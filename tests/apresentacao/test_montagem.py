"""A montagem do vídeo da demo mantém as ações em tempo real e comprime as esperas (análise, resposta)."""
import importlib.util
import sys
from pathlib import Path

ARQ = Path(__file__).resolve().parents[2] / "apresentacao" / "demo" / "montagem.py"
spec = importlib.util.spec_from_file_location("montagem", ARQ)
montagem = importlib.util.module_from_spec(spec)
sys.modules["montagem"] = montagem
spec.loader.exec_module(montagem)


def test_espera_longa_vira_poucos_segundos():
    partes = montagem.plano(duracao=100.0, esperas=[(10.0, 70.0)], max_espera=4.0)
    assert partes == [(0.0, 10.0, 1.0), (10.0, 70.0, 15.0), (70.0, 100.0, 1.0)]
    assert montagem.duracao_final(partes) == 44.0


def test_espera_curta_fica_em_tempo_real():
    assert montagem.plano(duracao=20.0, esperas=[(5.0, 8.0)], max_espera=4.0) == [(0.0, 20.0, 1.0)]


def test_esperas_fora_de_ordem_e_alem_do_fim():
    partes = montagem.plano(duracao=50.0, esperas=[(40.0, 90.0), (5.0, 25.0)], max_espera=5.0)
    assert partes == [(0.0, 5.0, 1.0), (5.0, 25.0, 4.0), (25.0, 40.0, 1.0), (40.0, 50.0, 2.0)]


def test_filtro_ffmpeg_corta_e_acelera_cada_parte():
    f = montagem.filtro([(0.0, 10.0, 1.0), (10.0, 70.0, 15.0)])
    assert "trim=start=0.000:end=10.000,setpts=(PTS-STARTPTS)/1.000[v0]" in f
    assert "trim=start=10.000:end=70.000,setpts=(PTS-STARTPTS)/15.000[v1]" in f
    assert f.endswith("[v0][v1]concat=n=2:v=1:a=0[out]")
