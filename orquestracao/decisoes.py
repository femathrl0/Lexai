"""Decisões dos DAGs `lexai_corpus` e `lexai_motor` como funções puras: o CI testa cada ramo sem o Airflow."""
from __future__ import annotations

import hashlib
from pathlib import Path

from orquestracao.etapas import RAIZ

COLUNAS = (("fonte esperada", "demo.taxa_fonte_esperada", "{:.3f}"), ("NLI", "demo.fidelidade_nli", "{:.3f}"),
           ("erros graves", "regressao.erros_graves", "{:.0f}"),
           ("recusas erradas", "demo.recusas_erradas_armadilha", "{:.0f}"), ("p50 (s)", "demo.latencia_p50", "{:.1f}"),
           ("tokens/resp.", "demo.tokens_por_resposta", "{:.0f}"))


def corpus_pode_seguir(ingestao: dict) -> tuple[bool, str]:
    """Só segue para a aprovação da Curadoria o corpus que passou na regressão."""
    versao = ingestao.get("versao", "?")
    if ingestao.get("aprovada"):
        return True, f"corpus {versao} passou na regressão"
    return False, (f"corpus {versao} reprovado na regressão: recall {ingestao.get('recall_candidata')} contra "
                   f"{ingestao.get('recall_em_uso')} da versão em uso")


def precisa_promover(decisao: dict, em_uso_atual: str) -> bool:
    """Sem desvio e com vencedor diferente do motor em uso."""
    return not decisao.get("desvio") and decisao.get("vencedor") != em_uso_atual


def _celula(valor, formato: str) -> str:
    return "—" if valor is None else formato.format(valor)


def resumo_para_aprovacao(decisao: dict, resultados: dict[str, dict]) -> str:
    """O markdown da tela de aprovação: os números lado a lado, o vencedor, o motivo e as execuções no MLflow."""
    cab = "| motor | " + " | ".join(c[0] for c in COLUNAS) + " |"
    linhas = [cab, "|" + "---|" * (len(COLUNAS) + 1)]
    for motor, m in resultados.items():
        linhas.append(f"| {motor} | " + " | ".join(_celula(m.get(k), f) for _, k, f in COLUNAS) + " |")
    partes = [f"**{decisao['vencedor']}** é o vencedor do portão." if not decisao.get("desvio") else
              f"**Desvio**: nenhum motor passou; fica **{decisao['vencedor']}**.",
              "", decisao.get("motivo", ""), "", *linhas]
    for motor, vetos in (decisao.get("vetos") or {}).items():
        partes.append(f"\n- vetado **{motor}**: " + "; ".join(vetos))
    if decisao.get("run_id"):
        partes.append(f"\nExecução do portão no MLflow: `runs:/{decisao['run_id']}`")
    return "\n".join(partes)


def prompts_sha256(pasta: Path = Path(RAIZ) / "prompts") -> str:
    """Hash estável da árvore de prompts: caminho relativo e conteúdo de cada arquivo, em ordem."""
    h = hashlib.sha256()
    for arq in sorted(p for p in pasta.rglob("*") if p.is_file()):
        h.update(arq.relative_to(pasta).as_posix().encode() + b"\0" + arq.read_bytes() + b"\0")
    return h.hexdigest()
