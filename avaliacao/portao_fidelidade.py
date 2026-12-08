"""Portão de fidelidade no CI (F3), sem LLM: cada erro grave já achado continua sendo pego.

Para cada caso de `avaliacao/regressao_fidelidade/casos.jsonl`:
- a resposta **corrigida** não pode ter erro grave;
- a resposta **ruim** tem de ser pega: erro grave nos casos `erro_grave`; alguma checagem acesa nos casos `perda`
  (o lado seguro, que não é grave, mas não pode passar despercebido).

A segunda condição testa o avaliador: se uma regra ficar cega, o CI fica vermelho.

    uv run python -m avaliacao.portao_fidelidade     # sai com 1 se houver falha
"""
from __future__ import annotations

import argparse
import sys

from avaliacao import checagens_advogado  # pelo módulo (não `from ... import`): o teste troca as funções
from avaliacao.conjuntos import carregar_regressao_bruto


def _checar(caso: dict, qual: str) -> dict[str, bool]:
    r = caso["respostas_gravadas"][qual]
    return checagens_advogado.checar(r["texto"], r["fontes"], com_documento=caso.get("com_documento", False),
                                     fontes_esperadas=caso["fontes_esperadas"] if caso.get("fonte_obrigatoria") else ())


def verificar(casos: list[dict]) -> list[str]:
    falhas = []
    for caso in casos:
        if checagens_advogado.erro_grave(_checar(caso, "corrigida")):
            falhas.append(f"{caso['id']}: a resposta corrigida tem erro grave")
        ruim = _checar(caso, "ruim")
        pega = checagens_advogado.erro_grave(ruim) if caso.get("tipo", "erro_grave") == "erro_grave" else any(ruim.values())
        if not pega:
            falhas.append(f"{caso['id']}: a resposta ruim passou sem ser pega ({caso.get('tipo', 'erro_grave')})")
    return falhas


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    casos = carregar_regressao_bruto()
    falhas = verificar(casos)
    for f in falhas:
        print(f"FALHA {f}")
    print(f"portão de fidelidade: {len(casos) - len({f.split(':')[0] for f in falhas})}/{len(casos)} casos ok")
    if falhas:
        sys.exit(1)


if __name__ == "__main__":
    main()
