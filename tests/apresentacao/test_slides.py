"""Estrutura do deck da banca (apresentacao/slides.md): 17 slides principais, nota em todos, imagens que existem e
caminhos relativos (o Pages serve em /Lexai/), tabelas e texto curtos para caber no projetor."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pytest

PASTA = Path(__file__).resolve().parents[2] / "apresentacao"
INTEGRANTES = ("Felipe", "Davi", "Laysa", "Mayara", "João")
# Diretivas locais do Marp num comentário de uma linha (`<!-- _class: lead -->`); o resto é nota do apresentador.
_DIRETIVA = re.compile(r"\s*_?(class|paginate|header|footer|backgroundColor|backgroundImage|color)\s*:[^\n]*$")


@dataclass
class Slide:
    texto: str
    notas: str
    reserva: bool


def slides() -> list[Slide]:
    bruto = (PASTA / "slides.md").read_text(encoding="utf-8")
    corpo = bruto.split("\n---\n", 1)[1] if bruto.startswith("---\n") else bruto  # tira o front matter
    saida = []
    for pedaco in re.split(r"\n---\n", corpo):
        comentarios = re.findall(r"<!--(.*?)-->", pedaco, flags=re.S)
        diretivas = [c for c in comentarios if _DIRETIVA.match(c)]
        notas = "\n".join(c.strip() for c in comentarios if c not in diretivas)
        texto = re.sub(r"<!--.*?-->", "", pedaco, flags=re.S)
        saida.append(Slide(texto=texto, notas=notas, reserva=any("reserva" in d for d in diretivas)))
    return saida


def principais() -> list[Slide]:
    return [s for s in slides() if not s.reserva]


def test_17_slides_principais():
    assert len(principais()) == 17


def test_todo_slide_tem_nota():
    sem = [i for i, s in enumerate(slides(), 1) if not s.notas.strip()]
    assert not sem, f"slides sem nota do apresentador: {sem}"


def test_capa_tem_os_cinco():
    capa = principais()[0].texto
    assert all(nome in capa for nome in INTEGRANTES)


def _imagens(texto: str) -> list[str]:
    return re.findall(r"!\[[^\]]*\]\(([^)\s]+)", texto) + re.findall(r'(?:src|poster)="([^"]+)"', texto)


def test_imagens_existem_e_sao_relativas():
    for i, s in enumerate(slides(), 1):
        for caminho in _imagens(s.texto):
            if caminho.startswith("http"):
                continue
            assert not caminho.startswith("/"), f"slide {i}: caminho absoluto {caminho}"
            assert (PASTA / caminho).exists(), f"slide {i}: {caminho} não existe"


def _linhas_de_tabela(texto: str) -> list[int]:
    """Número de linhas de corpo de cada tabela do slide (sem cabeçalho e separador)."""
    tabelas, atual = [], 0
    for linha in texto.splitlines():
        if linha.strip().startswith("|"):
            atual += 1
        elif atual:
            tabelas.append(atual - 2)
            atual = 0
    if atual:
        tabelas.append(atual - 2)
    return tabelas


def test_tabelas_curtas():
    for i, s in enumerate(principais(), 1):
        assert all(n <= 7 for n in _linhas_de_tabela(s.texto)), f"slide {i}: tabela longa demais"


def _palavras_fora_de_tabela(texto: str) -> int:
    linhas = [ln for ln in texto.splitlines() if not ln.strip().startswith("|")]
    limpo = re.sub(r"!\[[^\]]*\]\([^)]*\)|<[^>]+>|[#*_`>\-]", " ", "\n".join(linhas))
    return len(re.findall(r"\w+", limpo))


@pytest.mark.parametrize("i", range(17))
def test_texto_curto(i):
    assert _palavras_fora_de_tabela(principais()[i].texto) <= 40, f"slide {i + 1}: texto demais"
