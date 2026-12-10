"""Monta o vídeo da demo a partir da gravação bruta do `capturas.py --video`.

As ações (clicar, rolar, abrir "De onde veio") ficam em tempo real; as esperas longas (análise do documento, resposta
chegando) são aceleradas até durarem no máximo `max_espera` segundos. Saída em H.264 (toca no Chrome e no HTML do
Marp) e um quadro do fim do vídeo como capa.

Uso: uv run --no-project --with imageio-ffmpeg python apresentacao/demo/montagem.py
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

DEMO = Path(__file__).resolve().parent
IMG = DEMO.parent / "img"
MAX_ESPERA = 4.0

Parte = tuple[float, float, float]  # (início, fim, fator de aceleração)


def plano(duracao: float, esperas: list[tuple[float, float]], max_espera: float = MAX_ESPERA) -> list[Parte]:
    """Partes do vídeo: o que não é espera fica em 1x; a espera maior que `max_espera` é acelerada até caber nele."""
    partes: list[Parte] = []
    cursor = 0.0
    for ini, fim in sorted(esperas):
        ini, fim = max(ini, cursor), min(fim, duracao)
        if fim - ini <= max_espera:
            continue
        if ini > cursor:
            partes.append((cursor, ini, 1.0))
        partes.append((ini, fim, (fim - ini) / max_espera))
        cursor = fim
    if cursor < duracao:
        partes.append((cursor, duracao, 1.0))
    return partes


def duracao_final(partes: list[Parte]) -> float:
    return round(sum((fim - ini) / fator for ini, fim, fator in partes), 3)


def filtro(partes: list[Parte]) -> str:
    cortes = [f"[0:v]trim=start={ini:.3f}:end={fim:.3f},setpts=(PTS-STARTPTS)/{fator:.3f}[v{i}]"
              for i, (ini, fim, fator) in enumerate(partes)]
    rotulos = "".join(f"[v{i}]" for i in range(len(partes)))
    return ";".join(cortes) + f";{rotulos}concat=n={len(partes)}:v=1:a=0[out]"


def montar(bruto: Path, marcas: Path, saida: Path, capa: Path) -> float:
    import imageio_ffmpeg

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    dados = json.loads(marcas.read_text())
    partes = plano(dados["duracao"], [tuple(e) for e in dados["esperas"]])
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(bruto), "-filter_complex", filtro(partes),
                    "-map", "[out]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "26", "-movflags", "+faststart",
                    "-an", str(saida)], check=True)
    final = duracao_final(partes)
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-ss", f"{max(final - 1, 0):.2f}", "-i", str(saida),
                    "-frames:v", "1", str(capa)], check=True)
    return final


if __name__ == "__main__":
    brutos = sorted((DEMO / "bruto").glob("*.webm"), key=lambda p: p.stat().st_mtime)
    segundos = montar(brutos[-1], DEMO / "bruto" / "marcas.json", DEMO / "demo.mp4", IMG / "demo-capa.png")
    print(f"demo.mp4: {segundos:.0f} s")
