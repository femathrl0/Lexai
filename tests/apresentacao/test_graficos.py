"""Números do deck (apresentacao/graficos.py): cada um aparece, como está escrito, no arquivo de onde veio; os gráficos
saem desses números, sem valor digitado em imagem."""
from __future__ import annotations

import importlib.util
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]


def _graficos():
    spec = importlib.util.spec_from_file_location("graficos", RAIZ / "apresentacao" / "graficos.py")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules["graficos"] = modulo  # o dataclass procura o módulo aqui
    spec.loader.exec_module(modulo)
    return modulo


@pytest.mark.parametrize("chave", sorted(_graficos().NUMEROS) if (RAIZ / "apresentacao/graficos.py").exists() else ["-"])
def test_numero_aparece_na_origem(chave):
    n = _graficos().NUMEROS[chave]
    assert n.trecho in (RAIZ / n.origem).read_text(encoding="utf-8"), f"{chave}: {n.trecho!r} não está em {n.origem}"


def test_numeros_minimos_do_spec():
    numeros = _graficos().NUMEROS
    for chave in ("recusa_llm", "recusa_completo", "fonte_llm", "fonte_completo", "ndcg5", "nli", "f1_regras",
                  "f1_tfidf", "f1_lora", "advogado_corretas", "fonte_nao_chegou"):
        assert chave in numeros


def test_gera_os_graficos(tmp_path):
    gerados = _graficos().gerar(tmp_path)
    assert {p.name for p in gerados} == {"configuracoes.svg", "modelos.svg"}
    for p in gerados:
        raiz = ET.parse(p).getroot()
        assert raiz.tag.endswith("svg")
