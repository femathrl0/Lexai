"""Capturas do app em produção para o deck (slides 8 e 9) e, com --video, a gravação da demo.

Usa só documentos fictícios (`avaliacao/multimodal/`, gerados por `gerar_conjunto.py`) e o modo visitante: nada fica
guardado no servidor. Usa o Chrome instalado na máquina, sem baixar navegador.

    uv run --no-project --with playwright python apresentacao/demo/capturas.py            # capturas em apresentacao/img
    uv run --no-project --with playwright --with imageio-ffmpeg python apresentacao/demo/capturas.py --video

Com --video, a sessão é gravada e as esperas (análise, resposta chegando) ficam anotadas; `montagem.py` acelera só as
esperas e grava apresentacao/demo/demo.mp4 e apresentacao/img/demo-capa.png.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

RAIZ = Path(__file__).resolve().parents[2]
IMG = RAIZ / "apresentacao" / "img"
DEMO = RAIZ / "apresentacao" / "demo"
URL = "https://lexai-cbl.eastus.cloudapp.azure.com"
GERADOS = Path(os.environ.get("LEXAI_DADOS", RAIZ / "dados")) / "output"  # outro checkout: LEXAI_DADOS=...
PDF = GERADOS / "demo" / "sentenca_verbas_rescisorias.pdf"
FOTO_RUIM = GERADOS / "multimodal" / "sentenca_verbas_rescisorias" / "foto_desfocada_p1.jpg"

PERGUNTA = "O que a sentença decidiu sobre a multa do artigo 477?"
CONSELHO = "Vale a pena eu recorrer dessa decisão?"

_INICIO = [0.0]
ESPERAS: list[tuple[float, float]] = []  # segundos desde o início da gravação


@contextmanager
def espera():
    """Marca um trecho de espera, que a montagem do vídeo acelera."""
    ini = time.monotonic() - _INICIO[0]
    yield
    ESPERAS.append((round(ini, 2), round(time.monotonic() - _INICIO[0], 2)))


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
    with espera():
        _esperar_resposta(page, origem_antes)


def _esperar_resposta(page: Page, origem_antes: int | None) -> None:
    if origem_antes is not None:  # resposta com fonte: espera o "De onde veio" novo
        page.wait_for_function(
            "n => document.querySelectorAll('summary').length > n", arg=origem_antes, timeout=600_000)
    _estavel(page, "aside, .sidebar, body", limite=600)


def rodar(video: bool) -> None:
    IMG.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="chrome")
        opcoes = dict(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
        if video:
            opcoes |= dict(record_video_dir=str(DEMO / "bruto"), record_video_size={"width": 1440, "height": 900})
        ctx = nav.new_context(**opcoes)
        page = ctx.new_page()
        _INICIO[0] = time.monotonic()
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
        with espera():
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
        with espera():
            _estavel(page, "body", limite=240, quieto=8)
        page.screenshot(path=IMG / "cap-foto-ruim.png")

        duracao = time.monotonic() - _INICIO[0]
        ctx.close()
        nav.close()
    if video:
        from montagem import montar

        marcas = DEMO / "bruto" / "marcas.json"
        marcas.write_text(json.dumps({"duracao": round(duracao, 2), "esperas": ESPERAS}))
        bruto = sorted((DEMO / "bruto").glob("*.webm"), key=lambda p: p.stat().st_mtime)[-1]
        print(f"demo.mp4: {montar(bruto, marcas, DEMO / 'demo.mp4', IMG / 'demo-capa.png'):.0f} s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--video", action="store_true", help="grava a sessão e monta apresentacao/demo/demo.mp4")
    rodar(ap.parse_args().video)
