"""Números do deck e os gráficos feitos com eles.

Cada número guarda o arquivo de origem e o trecho exato em que aparece; `tests/apresentacao/test_graficos.py` confere
que o trecho continua lá. Os gráficos saem destes números, nunca de valor digitado na imagem.

    uv run python apresentacao/graficos.py      # regrava apresentacao/img/configuracoes.svg e modelos.svg
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RELATORIO = "docs/relatorio-final.md"

# Paleta validada (skill de dataviz): verde da família do app e laranja, contraste e daltonismo ok.
VERDE, LARANJA = "#00a37f", "#e0662a"
TEXTO, TEXTO_2, NEUTRO, GRADE = "#153f36", "#52665d", "#a9b5af", "#dce4df"


@dataclass(frozen=True)
class Numero:
    valor: float
    origem: str
    trecho: str  # o texto exato no arquivo de origem


NUMEROS: dict[str, Numero] = {
    # Comparação das 4 configurações (qwen3:8b, 15 perguntas; 4 devem ser recusadas, 11 têm fonte esperada)
    "recusa_llm": Numero(11 / 15, RELATORIO, "| LLM sozinha | 11/15 | 6/11 | 117 de 117 frases | 13 |"),
    "recusa_completo": Numero(15 / 15, RELATORIO, "| + RAG + reranker + verificador | 15/15 | 9/11 | 0 de 33 | 103 |"),
    "fonte_llm": Numero(6 / 11, RELATORIO, "| LLM sozinha | 11/15 | 6/11 |"),
    "fonte_rag": Numero(10 / 11, RELATORIO, "| + RAG | 15/15 | 10/11 | 0 de 34 | 53 |"),
    "fonte_reranker": Numero(9 / 11, RELATORIO, "| + RAG + reranker | 15/15 | 9/11 | 0 de 45 | 71 |"),
    "fonte_completo": Numero(9 / 11, RELATORIO, "| + RAG + reranker + verificador | 15/15 | 9/11 |"),
    "s_llm": Numero(13, RELATORIO, "117 de 117 frases | 13 |"),
    "s_rag": Numero(53, RELATORIO, "0 de 34 | 53 |"),
    "s_reranker": Numero(71, RELATORIO, "0 de 45 | 71 |"),
    "s_completo": Numero(103, RELATORIO, "0 de 33 | 103 |"),
    # Componentes
    "ndcg5": Numero(0.956, RELATORIO, "0,956 no teste"),
    "nli": Numero(0.912, RELATORIO, "precisão e recall de 0,912 nos 105 pares-ouro"),
    # Classificador de tipo (teste congelado): F1 e fases trocadas
    "f1_regras": Numero(0.942, RELATORIO, "| Regras do cabeçalho | F1 0,942 | 10 fases trocadas |"),
    "f1_tfidf": Numero(0.951, RELATORIO, "TF-IDF + LR: F1 0,951, mas 14 fases trocadas"),
    "f1_lora": Numero(0.898, RELATORIO, "F1 0,898 (1 época, 512 tokens) | 33 fases trocadas"),
    "fases_regras": Numero(10, RELATORIO, "F1 0,942 | 10 fases trocadas"),
    "fases_tfidf": Numero(14, RELATORIO, "F1 0,951, mas 14 fases trocadas"),
    "fases_lora": Numero(33, RELATORIO, "512 tokens) | 33 fases trocadas"),
    "f1_intencao_regras": Numero(1.0, RELATORIO, "F1 1,000 nos 35 casos reais"),
    "f1_intencao_tfidf": Numero(0.555, RELATORIO, "TF-IDF: F1 0,555 nos casos reais"),
    # Correção do advogado nas 111 respostas do motor A
    "advogado_corretas": Numero(3, RELATORIO, "| **Total** | **3** | **98** | **9** | **1** | **111** |"),
    "validador_aprovadas": Numero(96, RELATORIO, "96 de 111 aprovadas"),
    "fonte_nao_chegou": Numero(40, RELATORIO, "Sim em 36, em parte em 33 e **não em 40**"),
}


def _estilo():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "svg.fonttype": "none",  # texto como texto: o navegador usa a fonte do tema
        "font.family": "sans-serif",
        "font.sans-serif": ["Inter", "Helvetica Neue", "Arial", "DejaVu Sans"],
        "font.size": 17,
        "axes.edgecolor": GRADE,
        "axes.labelcolor": TEXTO_2,
        "xtick.color": TEXTO_2,
        "ytick.color": TEXTO_2,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "figure.facecolor": "none",
        "axes.facecolor": "none",
    })
    return plt


def _configuracoes(plt, saida: Path) -> Path:
    n = NUMEROS
    nomes = ["LLM sozinha", "+ RAG", "+ reranker", "+ verificador\n(sistema completo)"]
    recusa = [n["recusa_llm"].valor, 1.0, 1.0, n["recusa_completo"].valor]
    rotulo_recusa = ["11/15", "15/15", "15/15", "15/15"]
    fonte = [n["fonte_llm"].valor, n["fonte_rag"].valor, n["fonte_reranker"].valor, n["fonte_completo"].valor]
    rotulo_fonte = ["6/11", "10/11", "9/11", "9/11"]
    segundos = [n[k].valor for k in ("s_llm", "s_rag", "s_reranker", "s_completo")]

    fig, ax = plt.subplots(figsize=(11, 4.6))
    x, largura = range(len(nomes)), 0.36
    b1 = ax.bar([i - largura / 2 - 0.01 for i in x], [v * 100 for v in recusa], largura, color=VERDE,
                label="Recusa correta de conselho")
    b2 = ax.bar([i + largura / 2 + 0.01 for i in x], [v * 100 for v in fonte], largura, color=LARANJA,
                label="Fonte esperada encontrada")
    for barras, rotulos in ((b1, rotulo_recusa), (b2, rotulo_fonte)):
        for barra, r in zip(barras, rotulos, strict=True):
            ax.text(barra.get_x() + barra.get_width() / 2, barra.get_height() + 2, r, ha="center", va="bottom",
                    color=TEXTO, fontsize=16)
    ax.set_xticks(list(x), [f"{nome}\n{int(s)} s por pergunta" for nome, s in zip(nomes, segundos, strict=True)])
    ax.set_ylim(0, 115)
    ax.set_yticks([0, 50, 100], ["0%", "50%", "100%"])
    ax.yaxis.grid(True, color=GRADE, linewidth=1)
    ax.set_axisbelow(True)
    ax.tick_params(axis="x", length=0)
    ax.legend(loc="upper left", bbox_to_anchor=(0, 1.18), ncol=2, frameon=False, labelcolor=TEXTO)
    fig.tight_layout()
    destino = saida / "configuracoes.svg"
    fig.savefig(destino, format="svg", transparent=True)
    plt.close(fig)
    return destino


def _modelos(plt, saida: Path) -> Path:
    n = NUMEROS
    nomes = ["Regras (em uso)", "TF-IDF + LR", "BERTimbau + LoRA"]
    f1 = [n["f1_regras"].valor, n["f1_tfidf"].valor, n["f1_lora"].valor]
    fases = [n["fases_regras"].valor, n["fases_tfidf"].valor, n["fases_lora"].valor]
    cores = [VERDE, NEUTRO, NEUTRO]

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 3.4), sharey=True)
    y = list(range(len(nomes)))[::-1]
    # Pontos, não barras: a escala começa em 0,85 para mostrar a diferença, e barra cortada distorceria o tamanho.
    a1.scatter(f1, y, s=260, color=cores, zorder=3, edgecolors="white", linewidths=2)
    a1.set_xlim(0.85, 1.0)
    a1.set_xticks([0.85, 0.90, 0.95, 1.0], ["0,85", "0,90", "0,95", "1,00"])
    a1.set_title("F1 macro (maior é melhor)", loc="left", color=TEXTO, fontsize=17)
    for yi, v in zip(y, f1, strict=True):
        a1.text(v + 0.006, yi, f"{v:.3f}".replace(".", ","), va="center", color=TEXTO, fontsize=16)
    a2.barh(y, fases, color=cores, height=0.6)
    a2.set_xlim(0, 40)
    a2.set_xticks([0, 10, 20, 30, 40])
    a2.set_title("Fases trocadas, erro grave (menor é melhor)", loc="left", color=TEXTO, fontsize=17)
    for yi, v in zip(y, fases, strict=True):
        a2.text(v + 0.8, yi, f"{int(v)}", va="center", color=TEXTO, fontsize=16)
    a1.set_yticks(y, nomes)
    for a in (a1, a2):
        a.tick_params(axis="y", length=0)
        a.xaxis.grid(True, color=GRADE, linewidth=1)
        a.set_axisbelow(True)
    fig.tight_layout()
    destino = saida / "modelos.svg"
    fig.savefig(destino, format="svg", transparent=True)
    plt.close(fig)
    return destino


def gerar(saida: Path = PASTA / "img") -> list[Path]:
    saida.mkdir(parents=True, exist_ok=True)
    plt = _estilo()
    return [_configuracoes(plt, saida), _modelos(plt, saida)]


if __name__ == "__main__":
    for p in gerar():
        print(p)
