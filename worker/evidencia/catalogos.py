"""Leitura de catálogos RF05 (fases), RF08 (checklists) e glossário jurídico (RF07)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from comum.catalogo import checklists_api, fases_api

PASTA_CORPUS = Path(__file__).resolve().parents[2] / "corpus"

GLOSSARIO_TRABALHISTA: dict[str, str] = {
    "dispositivo": "Parte final da sentença ou acórdão em que o juiz declara o que foi acolhido ou recusado.",
    "fundamentação": "Trecho em que o juiz explica os motivos e as provas usadas para decidir.",
    "procedente": "O pedido analisado foi aceito pelo juiz.",
    "improcedente": "O pedido analisado foi recusado pelo juiz.",
    "parcialmente procedente": (
        "Só parte foi aceita. Quando a sentença diz 'julgo parcialmente procedentes os pedidos', alguns pedidos "
        "foram aceitos e outros recusados."
    ),
    "súmula": "Resumo de entendimento repetido e consolidado por um tribunal (como o TST).",
    "oj": "Orientação Jurisprudencial: entendimento consolidado por seção especializada do TST.",
    "trânsito em julgado": "Momento em que a decisão não admite mais recurso e se torna definitiva.",
    "prescrição": "Prazo legal para cobrar direitos na Justiça do Trabalho (art. 7º, XXIX, da Constituição).",
}


def carregar_catalogo_fases(raiz_corpus: Path = PASTA_CORPUS) -> dict[str, Any]:
    """Compatibilidade com o leitor legado, usando a mesma fonte do backend e do worker atual."""
    return fases_api(raiz_corpus / "catalogo")


def carregar_checklists_provas(raiz_corpus: Path = PASTA_CORPUS) -> dict[str, Any]:
    return checklists_api(raiz_corpus / "catalogo")
