"""Os dois motores com componentes falsos: sem LLM, banco nem modelos.

Servem aos testes (fixture `motores_falsos`) e ao teste a seco dos DAGs (`LEXAI_MOTOR_DUBLE=1` no avaliador): o grafo
inteiro do Airflow roda numa máquina sem o qwen3:8b.
"""
from __future__ import annotations

from worker.motores import Motor, MotorAgentes, MotorV36

TEXTO_V36 = "O intervalo para jornada de 8 horas é de no mínimo uma hora [Fonte 1]."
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
