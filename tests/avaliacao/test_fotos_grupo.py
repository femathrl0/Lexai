"""A coleta de #88 não produz métricas antes de receber fotos reais; motores falsos só nos testes."""
import json

import pytest
from PIL import Image

from avaliacao.multimodal import fotos_grupo
from contratos import Bloco, DocumentoLido, Pagina
from contratos.base import Posicao
from worker.leitura.leitor_multimodal import Leitura


@pytest.fixture
def coleta(tmp_path):
    dados = fotos_grupo.preparar(tmp_path)
    return tmp_path, dados


def salvar(pasta, dados):
    (pasta / "gabarito.json").write_text(json.dumps(dados), encoding="utf-8")


def capturar_fixtures(pasta, dados):
    # Quadrados artificiais servem apenas ao teste do validador, nunca como evidência de captura de celular.
    for i, foto in enumerate(dados["fotos"]):
        Image.new("RGB", (20, 20), (i * 10, 100, 100)).save(pasta / foto["arquivo"], format="PNG")
        foto["capturada"] = True
    salvar(pasta, dados)


def test_prepara_pdfs_e_roteiro_sem_inventar_capturas(coleta):
    pasta, dados = coleta
    assert len(list((pasta / "imprimir").glob("*.pdf"))) == 4
    assert len(dados["fotos"]) == 20
    assert all(not foto["capturada"] for foto in dados["fotos"])
    assert {foto["condicao"] for foto in dados["fotos"]} == set(fotos_grupo.CONDICOES)
    with pytest.raises(ValueError, match="pendente"):
        fotos_grupo.validar(pasta)
    with pytest.raises(ValueError, match="Já existe"):
        fotos_grupo.preparar(pasta)


def test_validador_recusa_copia_e_caminho_fora_da_coleta(coleta):
    pasta, dados = coleta
    capturar_fixtures(pasta, dados)
    assert len(fotos_grupo.validar(pasta)) == 20
    dados["fotos"][1]["arquivo"] = dados["fotos"][0]["arquivo"]
    salvar(pasta, dados)
    with pytest.raises(ValueError, match="duplicadas"):
        fotos_grupo.validar(pasta)
    with pytest.raises(ValueError, match="fora da pasta"):
        fotos_grupo.caminho_seguro(pasta, "../segredo.jpg")


def test_avaliacao_separa_recusas_de_cer_e_nao_exporta_texto(coleta):
    pasta, dados = coleta
    capturar_fixtures(pasta, dados)

    def documento(nome, arquivo):
        return DocumentoLido(tarefa_id=nome, origem="ocr", qualidade_leitura=0.9, paginas=[Pagina(numero=1, blocos=[
            Bloco(id="b1", texto="texto retornado pelo motor falso",
                  posicao=Posicao(pagina=1, x0=0, y0=0, x1=1, y1=1))])])

    def candidato(nome, arquivo):
        doc = documento(nome, arquivo)
        ruim = next(foto for foto in dados["fotos"] if foto["id"] == nome)["esperado"] == "recusar"
        return Leitura(doc, legivel=not ruim)

    resultado = fotos_grupo.avaliar_fotos(pasta, {"em_uso": documento, "candidato": candidato})
    assert resultado["resumo"]["em_uso"]["fotos"] == 20
    assert resultado["resumo"]["candidato"]["ruins_aceitas"] == 0
    assert resultado["resumo"]["candidato"]["ruins_recusadas"] > 0
    assert "texto retornado pelo motor falso" not in json.dumps(resultado)
    assert len(resultado["linhas"]) == 40


def test_motor_indisponivel_nao_conta_como_recusa_correta(coleta):
    pasta, dados = coleta
    capturar_fixtures(pasta, dados)

    def indisponivel(*args):
        raise ImportError("OCR não instalado")

    with pytest.raises(ImportError, match="OCR não instalado"):
        fotos_grupo.avaliar_fotos(pasta, {"em_uso": indisponivel})
