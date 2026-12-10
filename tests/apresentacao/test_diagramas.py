"""Diagramas do deck (apresentacao/img/*.svg): SVG válido, escalável e com os rótulos que o slide promete."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

IMG = Path(__file__).resolve().parents[2] / "apresentacao" / "img"

ROTULOS = {
    "arquitetura.svg": ("App", "Backend", "Redis", "Worker", "Postgres", "MLflow", "Airflow", "LLM", "ML"),
    "agentes.svg": ("Triagem", "Pesquisa", "Análise", "Comunicação", "Validação"),
    "ciclo-mlops.svg": ("avaliar", "portão", "aprovação", "promover", "smoke", "rollback"),
}


@pytest.mark.parametrize("nome", sorted(ROTULOS))
def test_diagrama_valido_com_rotulos(nome):
    raiz = ET.parse(IMG / nome).getroot()
    assert raiz.tag.endswith("svg") and raiz.get("viewBox")
    texto = " ".join(t.strip() for t in raiz.itertext())
    faltando = [r for r in ROTULOS[nome] if r not in texto]
    assert not faltando, f"{nome}: faltam {faltando}"
