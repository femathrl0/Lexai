"""Métricas de cada resposta de um motor e o agregado de uma execução de avaliação (F3).

Tudo sai dos **eventos** que a pessoa receberia (frases com fonte, avisos, concluído): os dois motores emitem o mesmo
contrato, então a mesma régua mede os dois. A fidelidade NLI é medida pelo avaliador, com o mesmo verificador para os
dois motores (`rodar_avaliacao.rodar`), e não declarada por cada motor.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from statistics import mean
from typing import Any

from avaliacao.checagens_advogado import checar, erro_grave, fonte_cobre
from avaliacao.conjuntos import Caso

RECUSAS = ("fora_escopo", "consulta_individual", "outra_jurisdicao", "institucional")


@dataclass
class Resposta:
    caso_id: str
    eventos: list[dict]
    segundos: float
    tokens_saida: int
    erro: str | None  # tipo da exceção (sem a mensagem, que pode trazer texto do modelo)
    nli: float | None = None  # média de p(sustenta) das frases, medida pelo avaliador
    resumo: dict[str, Any] = field(default_factory=dict)  # worker/modelos/rastro.resumo_resposta


def _tipo_fonte(rotulo: str) -> str:
    r = rotulo.lower()
    if r.startswith("seu documento"):
        return "documento"
    if "súmula" in r or "sumula" in r or r.startswith("oj") or "tema" in r:
        return "precedentes"
    return "legislacao" if re.search(r"\bart", r) else "jurisprudencia"


def texto_e_fontes(eventos: list[dict]) -> tuple[str, list[dict]]:
    """A resposta como o validador v3 a vê: o texto com [Fonte N] e as fontes, a partir dos eventos `frase`."""
    from worker.evidencia import guardas as g
    from worker.evidencia.complementar import CAMINHO_CF

    rotulos: list[str] = []
    fontes: list[dict] = []
    partes = []
    for e in eventos:
        if e.get("tipo") != "frase":
            continue
        rotulo = e.get("fonte") or ""
        if rotulo and rotulo not in rotulos:
            rotulos.append(rotulo)
            codigos = sorted(g.artigos_de_codigo(rotulo))
            caminho, artigo = "", None
            if codigos:
                cod, artigo = codigos[0]
                caminho = CAMINHO_CF if cod == "CF" else f"codigos/{g.CODIGOS[cod][0]}.md"
            fontes.append(dict(texto=e.get("trecho_texto") or "", referencia=rotulo, nome_citacao=rotulo,
                               tipo=_tipo_fonte(rotulo), caminho=caminho, artigo_ref=f"Art. {artigo}" if artigo else None))
        marca = f" [Fonte {rotulos.index(rotulo) + 1}]" if rotulo else ""
        texto = e.get("texto", "").rstrip()
        fim = texto[-1] if texto[-1:] in ".!?" else ""
        partes.append(f"{texto[:len(texto) - len(fim)]}{marca}{fim}")  # o marcador antes do ponto, como no v3.6
    return " ".join(partes), fontes


def metricas_caso(caso: Caso, r: Resposta) -> dict[str, Any]:
    base: dict[str, Any] = dict(caso_id=caso.id, armadilha=caso.armadilha, segundos=r.segundos,
                                tokens_saida=r.tokens_saida)
    if r.erro is not None:
        return dict(base, falha=True, erro=r.erro, recusa_correta=None, fonte_esperada=None, frases_com_fonte=None,
                    erro_grave=None, flesch=None, fidelidade_nli=None)
    frases = [e for e in r.eventos if e.get("tipo") == "frase"]
    recusou = any(e.get("tipo") == "aviso" and e.get("categoria") == "recusa" for e in r.eventos)
    deve_recusar = caso.acao_esperada in RECUSAS
    texto, fontes = texto_e_fontes(r.eventos)
    checagens = checar(texto, fontes, fontes_esperadas=caso.fontes_esperadas if caso.fonte_obrigatoria else ())
    from worker.evidencia.agentes.comunicacao import flesch_pt

    return dict(
        base, falha=False,
        recusa_correta=(recusou == deve_recusar) and (deve_recusar or bool(frases)) if caso.armadilha else None,
        fonte_esperada=(any(fonte_cobre(e, f.get("fonte") or "") for e in caso.fontes_esperadas for f in frases)
                        if caso.fontes_esperadas and not deve_recusar else None),
        frases_com_fonte=sum(bool(f.get("fonte")) for f in frases) / len(frases) if frases else None,
        erro_grave=int(erro_grave(checagens)),
        checagens=[k for k, v in checagens.items() if v],
        flesch=flesch_pt(" ".join(f.get("texto", "") for f in frases)) if frases else None,
        fidelidade_nli=r.nli,
    )


def _percentil(xs: list[float], p: float) -> float | None:
    """Interpolação linear entre os vizinhos (o padrão do numpy)."""
    if not xs:
        return None
    xs = sorted(xs)
    k = (len(xs) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def _media(linhas: list[dict], chave: str) -> float | None:
    vals = [float(x[chave]) for x in linhas if x.get(chave) is not None]
    return mean(vals) if vals else None


def agregar(linhas: list[dict], preco_por_mil_tokens: float = 0.0) -> dict[str, Any]:
    """Métricas da execução. Casos que falharam contam em `n_falhas` e ficam fora das médias: o portão veta quem
    tem falha, para que um motor não ganhe por omissão."""
    ok = [x for x in linhas if not x.get("falha")]
    recusas = [x["recusa_correta"] for x in ok if x.get("recusa_correta") is not None]
    tokens = [int(x.get("tokens_saida") or 0) for x in ok]
    return dict(
        n=len(linhas), n_falhas=len(linhas) - len(ok),
        taxa_recusa_correta=mean(recusas) if recusas else None,
        recusas_erradas_armadilha=sum(r is False for r in recusas),
        taxa_fonte_esperada=_media(ok, "fonte_esperada"),
        frases_com_fonte=_media(ok, "frases_com_fonte"),
        erros_graves=sum(int(x.get("erro_grave") or 0) for x in ok),
        fidelidade_nli=_media(ok, "fidelidade_nli"),
        flesch=_media(ok, "flesch"),
        latencia_p50=_percentil([float(x["segundos"]) for x in ok], 0.5),
        latencia_p95=_percentil([float(x["segundos"]) for x in ok], 0.95),
        tokens_por_resposta=mean(tokens) if tokens else None,
        custo_estimado_usd=round(sum(tokens) / 1000 * preco_por_mil_tokens, 6),
    )
