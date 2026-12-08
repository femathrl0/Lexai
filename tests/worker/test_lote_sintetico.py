"""Primeiro lote de leitura (#8). Nenhum PDF ou trecho é publicado pelo teste."""
import json
from pathlib import Path

import pytest

from avaliacao.auditar_acervo import PADROES
from scripts.gerar_pdfs_demo import gerar
from worker.leitura.anonimizador import anonimizar_texto
from worker.leitura.extracao import mascarar_documento, nomes_rotulados
from worker.leitura.leitor import ler_pdf

PASTA = Path(__file__).resolve().parents[2] / "avaliacao/multimodal/documentos"
GABARITO = json.loads((PASTA / "gabarito.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("doc", [nome for nome in GABARITO if not nome.startswith("_")])
def test_pdf_nativo_mascara_partes_e_identificadores(tmp_path, doc):
    pdf = tmp_path / f"{doc}.pdf"
    gerar(PASTA / f"{doc}.txt", pdf)
    lido = ler_pdf(doc, str(pdf))
    assert lido.origem == "nativo"
    texto = "\n".join(b.texto for p in lido.paginas for b in p.blocos)
    nomes = GABARITO[doc]["nomes"]
    assert all(nome in texto for nome in nomes)
    assert PADROES["processo_cnj"].search(texto)
    limpo, contagens = anonimizar_texto(texto)
    assert contagens["processo"] == 1
    assert "art" in limpo.lower()
    rotulados = nomes_rotulados(texto)
    for resultado in (limpo, mascarar_documento(texto, rotulados)[0]):
        normalizado = " ".join(resultado.casefold().split())
        assert not any(nome.casefold() in normalizado for nome in nomes + rotulados)
        assert not any(p.search(resultado) for p in PADROES.values())


def test_testemunha_empregador_endereco_e_saude():
    texto = ("Testemunha: Ana Exemplo (presente)\nEmpregador: Firma Teste S.A.\n"
             "Endereço: Rua Fictícia, 123\nAna\nExemplo trabalhou na Firma Teste S.A. CID-10 F32.1")
    limpo, contagens = anonimizar_texto(texto)
    assert contagens == {"pessoa": 4, "endereco": 1, "saude": 1}
    assert "trabalhou" in limpo
    for valor in ("Exemplo", "Firma", "Fictícia", "F32"):
        assert valor not in limpo
