"""Capturas do app em produção (análise, resposta, origem, recusa e foto ruim): plano B da demo ao vivo.

Usa só documentos fictícios (`avaliacao/multimodal/`, gerados por `gerar_conjunto.py`) e o modo visitante: nada fica
guardado no servidor. Usa o Chrome instalado na máquina, sem baixar navegador.

    uv run --no-project --with playwright python apresentacao/demo/capturas.py            # capturas em apresentacao/img
"""
from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

RAIZ = Path(__file__).resolve().parents[2]
IMG = RAIZ / "apresentacao" / "img"
URL = "https://lexai-cbl.eastus.cloudapp.azure.com"
GERADOS = Path(os.environ.get("LEXAI_DADOS", RAIZ / "dados")) / "output"  # outro checkout: LEXAI_DADOS=...
PDF = GERADOS / "demo" / "sentenca_verbas_rescisorias.pdf"
FOTO_RUIM = GERADOS / "multimodal" / "sentenca_verbas_rescisorias" / "foto_desfocada_p1.jpg"

PERGUNTA = "O que a sentença decidiu sobre a multa do artigo 477?"
CONSELHO = "Vale a pena eu recorrer dessa decisão?"

def _estavel(page: Page, alvo: str, limite: float, quieto: float = 6.0) -> None:
    """Espera o texto de `alvo` parar de mudar por `quieto` segundos (a resposta chega frase a frase)."""
    fim, ultimo, desde = time.monotonic() + limite, None, time.monotonic()
    while time.monotonic() < fim:
        texto = page.locator(alvo).inner_text()
        if texto != ultimo:
            ultimo, desde = texto, time.monotonic()
        elif time.monotonic() - desde >= quieto:
            return
        page.wait_for_timeout(1000)


def _perguntar(page: Page, texto: str, origem_antes: int | None = None) -> None:
    caixa = page.get_by_label("Sua dúvida trabalhista")
    caixa.fill(texto)
    page.wait_for_timeout(600)
    page.get_by_role("button", name="Enviar pergunta").click()
    _esperar_resposta(page, origem_antes)


def _esperar_resposta(page: Page, origem_antes: int | None) -> None:
    if origem_antes is not None:  # resposta com fonte: espera o "De onde veio" novo
        page.wait_for_function(
            "n => document.querySelectorAll('summary').length > n", arg=origem_antes, timeout=600_000)
    _estavel(page, "aside, .sidebar, body", limite=600)


def rodar() -> None:
    IMG.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="chrome")
        ctx = nav.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        page = ctx.new_page()
        page.on("dialog", lambda d: d.accept())

        page.goto(URL)
        page.wait_for_timeout(1500)
        page.get_by_text("Usar sem conta").first.click()
        page.get_by_role("button", name="Enviar documento").first.wait_for()
        page.wait_for_timeout(1500)

        # 1. Documento fictício → análise
        page.get_by_role("button", name="Enviar documento").first.click()
        page.locator('input[type=file][accept^="application/pdf"]').set_input_files(PDF)
        page.wait_for_timeout(1200)
        page.get_by_role("button", name="Continuar para análise").click()
        page.get_by_text("Análise concluída").first.wait_for(timeout=600_000)  # a aba Resumo aparece antes do fim
        _estavel(page, "main", limite=120, quieto=4)
        page.screenshot(path=IMG / "cap-analise.png")

        # 2. Pergunta técnica → resposta com fonte → "De onde veio esta resposta"
        antes = page.locator("summary").count()
        _perguntar(page, PERGUNTA, origem_antes=antes)
        page.screenshot(path=IMG / "cap-resposta.png")
        origem = page.locator("summary", has_text="De onde veio esta resposta").last
        origem.click()
        page.wait_for_timeout(1500)
        origem.scroll_into_view_if_needed()
        page.screenshot(path=IMG / "cap-origem.png")

        # 3. Pedido de conselho → recusa
        _perguntar(page, CONSELHO)
        page.screenshot(path=IMG / "cap-recusa.png")

        # 4. Foto ruim → pede outra foto
        page.get_by_role("button", name="Enviar documento").first.click()
        page.locator('input[type=file][accept^="application/pdf"]').set_input_files(FOTO_RUIM)
        page.wait_for_timeout(1200)
        page.get_by_role("button", name="Continuar para análise").click()
        _estavel(page, "body", limite=240, quieto=8)
        page.screenshot(path=IMG / "cap-foto-ruim.png")

        ctx.close()
        nav.close()


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    rodar()
