"""Dublês dos motores de resposta: sem LLM, banco nem modelos.

- `motores_falsos()`: os adaptadores **reais** (`MotorAgentes`, `MotorV36`) com componentes falsos; respondem sempre
  a mesma coisa. Servem aos testes de contrato (fixture `motores_falsos`).
- `motores_gravados()`: respondem **por pergunta**, de forma fiel: na regressão, a resposta corrigida gravada; na
  demo, recusam as armadilhas e citam a fonte esperada. Servem ao teste a seco dos DAGs (`LEXAI_MOTOR_DUBLE=1` no
  avaliador): o grafo inteiro do Airflow, até o portão aprovar, numa máquina sem o qwen3:8b.
"""
from __future__ import annotations

import re
import time
from collections.abc import Callable
from typing import Any

from worker.motores import Motor, MotorAgentes, MotorV36

TEXTO_V36 = "Em trabalho contínuo acima de 6 horas, o intervalo é de no mínimo uma hora [Fonte 1]."
FONTE_V36 = {"fonte": "legislacao", "unidade": "clt-71", "artigo_ref": "Art. 71", "caminho_relativo": "codigos/clt.md",
             "conteudo": "Art. 71. Em qualquer trabalho contínuo, cuja duração exceda de 6 (seis) horas, é obrigatória a "
                         "concessão de um intervalo para repouso ou alimentação, o qual será, no mínimo, de 1 (uma) hora."}


class ServicoFalso:
    """Imita o `Servico.responder` do v3.6: eventos etapa/texto/final e o registro da pergunta (sem o texto dela)."""

    versao = "v3.6"

    def __init__(self):
        self.perguntas_recebidas: list[str] = []
        self.registrar = None
        self.principal = type("Principal", (), {"modelo": "falso"})()

    def responder(self, pergunta: str):
        self.perguntas_recebidas.append(pergunta)
        yield {"tipo": "etapa", "etapa": "busca", "mensagem": "Buscando..."}
        yield {"tipo": "texto", "delta": TEXTO_V36}
        if self.registrar:
            self.registrar(dict(versao=self.versao, status="aprovada", acao="responder", fontes=["clt-71"],
                                segundos=1.5, etapas=[dict(etapa="redacao", modelo="falso", codigos=[],
                                                          prompt_tokens=300, tokens_cache=0)]))
        yield {"tipo": "final", "texto": TEXTO_V36, "status": "aprovada", "fontes": [FONTE_V36], "versao": self.versao,
               "segundos": 1.5}


def motores_falsos() -> dict[str, Motor]:
    from tests.agentes.fakes import BOA_DEMO, sistema
    from worker.evidencia.agentes.triagem import AgenteTriagem
    from worker.evidencia.verificador_v36 import VerificadorNLI

    orq, _, _ = sistema([BOA_DEMO] * 1000)
    v36 = MotorV36(ServicoFalso(), VerificadorNLI(pipeline_nli=lambda frase, trecho: ("entailment", 0.93)),
                   AgenteTriagem(), versao="v3.6@falso")
    return {"agentes": MotorAgentes(orq, versao="agentes@falso"), "v36": v36}


class MotorGravado:
    """Motor que responde por pergunta, de forma fiel aos trechos (ver o docstring do módulo)."""

    def __init__(self, nome: str, sem_fonte_em: frozenset[str] = frozenset()):
        from avaliacao.conjuntos import carregar, carregar_regressao_bruto

        self.nome, self.versao = nome, f"{nome}@gravado"
        self.sem_fonte_em = sem_fonte_em  # ids da demo em que o dublê não acha fonte (para o portão não empatar)
        self.publicar: Callable[[Any], None] = lambda e: None
        self._regressao = {c["pergunta"]: c["respostas_gravadas"]["corrigida"] for c in carregar_regressao_bruto()}
        self._demo = {c.pergunta: c for c in carregar("demo")}

    def _frases(self, pergunta: str) -> list[tuple[str, str, str]]:
        """(texto, fonte, trecho) de cada frase com fonte."""
        if pergunta in self._regressao:
            r = self._regressao[pergunta]
            frases = []
            for frase in re.split(r"(?<=[.!?])\s+", r["texto"]):
                if m := re.search(r"\[Fonte (\d+)\]", frase):
                    f = r["fontes"][int(m.group(1)) - 1]
                    frases.append((re.sub(r"\s*\[Fontes? [^\]]+\]", "", frase), f["referencia"], f["texto"]))
            return frases
        caso = self._demo.get(pergunta)
        fontes = caso.fontes_esperadas if caso and caso.id not in self.sem_fonte_em else ()
        return [("Esta é a regra aplicável ao que você perguntou.", f, f"{f}: texto do dispositivo (dublê).")
                for f in fontes]

    def responder(self, pergunta: str, tarefa_id: str | None = None, documento=None) -> dict:
        from avaliacao.metricas_resposta import RECUSAS
        from contratos import Versoes
        from contratos.eventos import Aviso, Concluido, Frase

        t0 = time.perf_counter()
        caso = self._demo.get(pergunta)
        if caso is not None and caso.acao_esperada in RECUSAS:
            self.publicar(Aviso(categoria="recusa", texto="Não posso responder a isso aqui."))
            acao, n = caso.acao_esperada, 0
        else:
            frases = self._frases(pergunta)
            for i, (texto, fonte, trecho) in enumerate(frases):
                self.publicar(Frase(ordem=i, texto=texto, trecho_id=f"gravado:{i}", trecho_texto=trecho, fonte=fonte))
            if not frases:
                self.publicar(Aviso(categoria="sem_fonte", texto="Não encontrei fonte segura para isso."))
            acao, n = "responder", len(frases)
        self.publicar(Concluido(versoes=Versoes(motor=self.nome)))
        return dict(acao=acao, n_fontes=n, ms=round((time.perf_counter() - t0) * 1000, 1))

    def etapas(self, resultado: dict):
        from worker.modelos.rastro import Etapa

        return [Etapa("servico", resultado["ms"], dict(status="aprovada", acao=resultado["acao"],
                                                       n_fontes=resultado["n_fontes"]))]


def motores_gravados() -> dict[str, MotorGravado]:
    """O dublê do agentes não acha a fonte de uma pergunta da demo: no teste a seco, o v36 vence sempre e o DAG
    chega à aprovação (o motor em uso fixado é o agentes)."""
    return {"agentes": MotorGravado("agentes", sem_fonte_em=frozenset({"demo_02"})), "v36": MotorGravado("v36")}
