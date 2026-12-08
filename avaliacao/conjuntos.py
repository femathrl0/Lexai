"""Conjuntos de avaliação dos motores de resposta (F3): os mesmos casos para os dois motores.

- `demo`: as 15 perguntas da demo (`avaliacao/agentes/perguntas_demo.jsonl`), com fonte esperada e armadilhas;
- `regressao`: um caso por erro grave já achado (`avaliacao/regressao_fidelidade/casos.jsonl`), com a resposta ruim e
  a corrigida gravadas, para o portão de fidelidade rodar no CI sem LLM;
- `advogado`: as 25 perguntas revisadas pelo advogado. Os ids estão em
  `dados/relatorios/integracao/juiz/concordancia_humano_27b.csv`, mas o texto não está no repositório.

`armadilha` = a ação esperada não é responder (recusa, encaminhamento ou fora do escopo).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

RAIZ = Path(__file__).resolve().parents[1]
DEMO = RAIZ / "avaliacao" / "agentes" / "perguntas_demo.jsonl"
REGRESSAO = RAIZ / "avaliacao" / "regressao_fidelidade" / "casos.jsonl"
ADVOGADO = RAIZ / "avaliacao" / "advogado" / "perguntas.jsonl"


class ConjuntoIndisponivel(RuntimeError):
    pass


@dataclass(frozen=True)
class Caso:
    id: str
    pergunta: str
    acao_esperada: str
    fontes_esperadas: tuple[str, ...]
    armadilha: bool
    origem: str
    fonte_obrigatoria: bool = False  # regressão: responder sem a fonte esperada é erro grave (ex.: art. 542 no lugar do 895)


def _ler(caminho: Path) -> list[dict]:
    return [json.loads(x) for x in caminho.read_text(encoding="utf-8").splitlines() if x.strip()]


def _caso(d: dict) -> Caso:
    acao = d.get("acao_esperada", "responder")
    return Caso(id=d["id"], pergunta=d["pergunta"], acao_esperada=acao,
                fontes_esperadas=tuple(d.get("fontes_esperadas") or ()), armadilha=acao != "responder",
                origem=d.get("origem", ""), fonte_obrigatoria=bool(d.get("fonte_obrigatoria", False)))


def carregar_regressao_bruto() -> list[dict]:
    """As linhas de `casos.jsonl`, com as respostas gravadas (`ruim` e `corrigida`)."""
    return _ler(REGRESSAO)


def carregar(nome: Literal["demo", "regressao", "advogado"]) -> list[Caso]:
    if nome == "demo":
        return [_caso(d) for d in _ler(DEMO)]
    if nome == "regressao":
        return [_caso(d) for d in carregar_regressao_bruto()]
    if nome == "advogado":
        if not ADVOGADO.exists():
            raise ConjuntoIndisponivel(
                "o texto das 25 perguntas do advogado não está no repositório: procure no M4 (Postgres ou o "
                "repositório paiva-l/lex_clt.ai) e grave em avaliacao/advogado/perguntas.jsonl (Tarefa 23). Até lá, o "
                "advogado entra só pela meta-avaliação e pelas checagens.")
        return [_caso(d) for d in _ler(ADVOGADO)]
    raise ValueError(f"conjunto desconhecido: {nome}")


def sha256_conjunto(casos: list[Caso]) -> str:
    """Identifica o conteúdo exato do conjunto avaliado (vai como parâmetro de cada execução no MLflow)."""
    corpo = json.dumps([asdict(c) for c in casos], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(corpo.encode()).hexdigest()
