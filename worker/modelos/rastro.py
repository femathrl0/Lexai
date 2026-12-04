"""Rastro numérico de cada resposta, igual para os dois motores (B: agentes; A: v3.6).

Cada resposta vira uma lista de `Etapa`: uma por agente (motor B) ou por etapa do serviço (motor A), com o tempo e
**só números e identificadores**: tokens, nº de trechos, notas do reranker, frases aprovadas, p(sustenta) do NLI.
É o formato que o MLflow Tracing (`enviar_mlflow`), o resumo do monitoramento e o avaliador consomem.

Garantia de LGPD (RNF01): nenhum texto livre sai daqui. `checar_sem_texto` recusa chaves de conteúdo
(`CAMPOS_PROIBIDOS`) e qualquer valor de texto que não tenha cara de identificador (frase com espaço, por exemplo).
É uma lista de formatos permitidos, não de conteúdos proibidos: um CPF dentro de uma frase é barrado pelo espaço,
sem precisar reconhecer o CPF.
"""
from __future__ import annotations

import logging
import os
import re
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from statistics import mean
from typing import Any

from worker.modelos.monitoramento import CAMPOS_PROIBIDOS

Valor = int | float | bool | str
log = logging.getLogger("worker.rastro")
IDENTIFICADOR = re.compile(r"^[\w.:@/,+-]{0,80}$")


class TextoLivreNoRastro(ValueError):
    pass


@dataclass(frozen=True)
class Etapa:
    nome: str
    ms: float | None
    atributos: dict[str, Valor] = field(default_factory=dict)


def checar_sem_texto(atributos: dict[str, Any]) -> None:
    for chave, valor in atributos.items():
        if chave in CAMPOS_PROIBIDOS:
            raise TextoLivreNoRastro(f"chave de conteúdo no rastro: {chave}")
        if isinstance(valor, str) and not IDENTIFICADOR.match(valor):
            raise TextoLivreNoRastro(f"valor com cara de texto livre em '{chave}'")
        if valor is not None and not isinstance(valor, Valor):
            raise TextoLivreNoRastro(f"valor não escalar em '{chave}'")


def _limpo(atributos: dict[str, Any]) -> dict[str, Valor]:
    """Sem `None`: o atributo ausente fica fora, para não confundir 'não medido' com zero."""
    return {k: v for k, v in atributos.items() if v is not None}


def _numeros(xs: Iterable[Any]) -> list[float]:
    return [float(x) for x in xs if isinstance(x, int | float) and not isinstance(x, bool)]


# --- motor B (agentes) ---

def _triagem(d: dict) -> dict[str, Any]:
    sinais = [str(s) for s in d.get("sinais") or []]
    return dict(acao=d.get("acao"), sinais=",".join(sinais), n_sinais=len(sinais))


def _pesquisa(d: dict) -> dict[str, Any]:
    trechos = d.get("trechos") or []
    notas = _numeros(t.get("nota") for t in trechos)
    return dict(n_trechos=len(trechos), n_do_documento=d.get("do_documento"),
                nota_max=max(notas) if notas else None, nota_media=round(mean(notas), 4) if notas else None,
                buscador=d.get("buscador"))


def _geracao(d: dict) -> dict[str, Any]:
    llm = {f"llm_{k}": v for k, v in (d.get("llm") or {}).items()}
    return dict(n_frases=len(d.get("frases") or []), prompt=d.get("prompt"), prompt_sha256=d.get("prompt_sha256"),
                modelo=d.get("modelo"), legibilidade_antes=d.get("legibilidade_antes"),
                legibilidade_depois=d.get("legibilidade_depois"), **llm)


def _validacao(d: dict, tipo: str, para: str) -> dict[str, Any]:
    julg = d.get("julgamento") or []
    ps = _numeros((j.get("nli") or {}).get("sustenta") for j in julg)
    devolucao = tipo == "devolucao"
    return dict(n_aprovadas=sum(bool(j.get("aprovada")) for j in julg),
                n_reprovadas=sum(not j.get("aprovada") for j in julg),
                devolucao=devolucao, devolver_para=para if devolucao else None,
                p_sustenta_media=round(mean(ps), 4) if ps else None, p_sustenta_min=min(ps) if ps else None)


def etapas_motor_b(registro: dict) -> list[Etapa]:
    """`registro` é `EstadoTarefa.para_registro()`: uma etapa por mensagem de resultado, aviso ou devolução."""
    etapas = []
    for m in (registro.get("rastro") or {}).get("mensagens", []):
        if m.get("tipo") == "pedido":
            continue
        nome, d = m["de"], m.get("dados") or {}
        if nome == "triagem":
            attrs = _triagem(d)
        elif nome == "pesquisa":
            attrs = _pesquisa(d)
        elif nome in ("analise", "comunicacao"):
            attrs = _geracao(d)
        elif nome == "validacao":
            attrs = _validacao(d, m.get("tipo"), m.get("para"))
        else:
            attrs = {}
        attrs = _limpo(attrs)
        checar_sem_texto(attrs)
        etapas.append(Etapa(nome, m.get("ms"), attrs))
    return etapas


# --- motor A (v3.6) ---

def etapas_motor_a(reg: dict) -> list[Etapa]:
    """`reg` é o registro do `Servico.responder` (worker/evidencia/servico.py): etapas + uma etapa `servico` final."""
    etapas = []
    for e in reg.get("etapas") or []:
        attrs = dict(etapa=e.get("etapa"), modelo=e.get("modelo"), prompt_tokens=e.get("prompt_tokens"),
                     tokens_cache=e.get("tokens_cache"),
                     n_chamadas=len(e["chamadas"]) if isinstance(e.get("chamadas"), list) else None,
                     n_escolhidas=len(e["escolhidas"]) if isinstance(e.get("escolhidas"), list) else None,
                     n_codigos=len(e["codigos"]) if isinstance(e.get("codigos"), list) else None,
                     erro=bool(e.get("erro")))  # o texto do erro pode trazer saída do modelo: só o fato
        attrs = _limpo(attrs)
        checar_sem_texto(attrs)
        etapas.append(Etapa(str(e.get("etapa")), None, attrs))
    seg = reg.get("segundos")
    attrs = _limpo(dict(status=reg.get("status"), acao=reg.get("acao"), n_fontes=len(reg.get("fontes") or [])))
    checar_sem_texto(attrs)
    etapas.append(Etapa("servico", round(seg * 1000, 1) if isinstance(seg, int | float) else None, attrs))
    return etapas


# --- resumo de uma resposta ---

def resumo_resposta(etapas: list[Etapa], *, motor: str, versao: str) -> dict[str, int | float | str | bool | None]:
    def soma(*chaves: str) -> int:
        return int(sum(_numeros(e.atributos.get(k) for e in etapas for k in chaves)))

    validacoes = [e.atributos for e in etapas if e.nome == "validacao"]
    servico = next((e.atributos for e in etapas if e.nome == "servico"), None)
    acao = next((e.atributos.get("acao") for e in etapas if e.nome in ("triagem", "servico")), None)
    if validacoes:
        final = validacoes[-1]
        liberadas = int(final.get("n_aprovadas", 0))
        geradas = liberadas + int(final.get("n_reprovadas", 0))
        sem_fonte = liberadas == 0
        nli = final.get("p_sustenta_media")
    else:  # motor A não separa frases: conta pelas fontes da resposta final
        liberadas = geradas = 0
        sem_fonte = not (servico or {}).get("n_fontes")
        nli = None
    # Motor A: o tempo total do serviço (as etapas internas não têm ms). Motor B: a soma dos agentes.
    total = next((e.ms for e in etapas if e.nome == "servico"), None)
    latencia = total if total is not None else sum(e.ms or 0 for e in etapas)
    return dict(motor=motor, versao=versao, latencia_ms=round(latencia, 1),
                tokens_entrada=soma("llm_prompt_tokens", "prompt_tokens"),
                tokens_saida=soma("llm_tokens_saida", "tokens_saida"),
                frases_geradas=geradas, frases_liberadas=liberadas,
                taxa_liberacao=liberadas / geradas if geradas else 0.0,
                guardas_acionadas=soma("n_sinais", "n_reprovadas", "n_codigos"),
                devolucoes=sum(bool(v.get("devolucao")) for v in validacoes),
                nli_media=float(nli) if isinstance(nli, int | float) else None,
                sem_fonte=bool(sem_fonte and acao == "responder"))


# --- envio ao MLflow Tracing ---

EXPERIMENTO = "lexai-respostas"  # os traces das respostas, separados das avaliações
_TIPO_SPAN = {"pesquisa": "RETRIEVER", "escolha": "LLM", "redacao": "LLM", "revisao": "LLM", "fallback": "LLM",
              "ferramenta": "TOOL", "servico": "CHAIN"}


def _tipo_span(nome: str) -> str:
    return _TIPO_SPAN.get(nome, "AGENT")


def enviar_mlflow(etapas: list[Etapa], *, motor: str, versao: str, tarefa_id: str, mlflow=None) -> str | None:
    """Grava o trace da resposta: um span raiz `resposta` e um filho por etapa, em cascata. Devolve o trace_id.

    Nunca levanta: sem MLflow (URI ausente, servidor fora do ar em 3 s, erro do store) devolve None e a resposta
    segue. A exportação do MLflow 3 é assíncrona, então isto não espera o trace chegar ao servidor.
    Desligado com `LEXAI_RASTRO=0`.
    """
    if os.getenv("LEXAI_RASTRO") == "0":
        return None
    try:
        if mlflow is None:
            from worker.modelos.registro import _cliente_mlflow

            if _cliente_mlflow(os.getenv("MLFLOW_TRACKING_URI")) is None:
                return None
            import mlflow  # noqa: PLC0415 - só o worker com MLflow configurado chega aqui

        from worker.modelos.monitoramento import tarefa_hash

        resumo = _limpo(resumo_resposta(etapas, motor=motor, versao=versao))
        duracoes = [int((e.ms or 0) * 1e6) for e in etapas]
        # O rastro é gravado depois da resposta: os inícios são reconstruídos a partir de agora menos o total.
        inicio = time.time_ns() - sum(duracoes)
        experimento = mlflow.set_experiment(os.getenv("LEXAI_RASTRO_EXPERIMENTO", EXPERIMENTO))
        raiz = mlflow.start_span_no_context(name="resposta", span_type="CHAIN", start_time_ns=inicio,
                                            experiment_id=experimento.experiment_id,
                                            attributes={**resumo, "tarefa": tarefa_hash(tarefa_id)})
        t = inicio
        for etapa, dur in zip(etapas, duracoes, strict=True):
            filho = mlflow.start_span_no_context(name=etapa.nome, span_type=_tipo_span(etapa.nome), parent_span=raiz,
                                                 attributes=dict(etapa.atributos), start_time_ns=t)
            t += dur
            filho.end(end_time_ns=t)
        raiz.end(end_time_ns=t)
        return raiz.trace_id
    except Exception:  # noqa: BLE001 - observabilidade nunca derruba a resposta
        log.warning("rastro não enviado ao MLflow", exc_info=True)
        return None
