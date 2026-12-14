from __future__ import annotations

import os
from dataclasses import replace

from contratos.agentes import DecisaoTriagem, EstadoTarefa
from worker.evidencia import decisao_processo, glossario, guardas
from worker.evidencia.explicador import RESPOSTAS_FIXAS

from .base import Agente, Saida

# Regras trazidas do lex_clt.ai (docs/contribuicoes/triagem-classificador-mcp.md). Desligadas por padrão: o
# comportamento em produção só muda quando a variável vale "1".
#   LEXAI_GLOSSARIO_TRIAGEM: pergunta que é só a definição de um termo do glossário recebe o verbete, sem busca nem LLM.
#   LEXAI_PEDIR_DOCUMENTO: pergunta sobre uma decisão do próprio processo, sem documento enviado, recebe o pedido da
#   foto ou do PDF, com a explicação geral daquela situação (resultado, recurso, pagamento, prazo, intimação…).
# Ações que podem ser só uma definição ("O que significa petição inicial no meu processo?" chega como consulta
# individual; o padrão do verbete exige a pergunta inteira no formato de definição).
_PODE_SER_DEFINICAO = ("responder", "orientar_sem_aconselhar", "fora_escopo", "institucional", "consulta_individual")
_PODE_SER_DECISAO = ("consulta_individual", "responder", "orientar_sem_aconselhar", "fora_escopo")


def _ligada(variavel: str) -> bool:
    return os.getenv(variavel, "0").strip() == "1"


class AgenteTriagem(Agente):
    nome = "triagem"
    responsabilidade = ("Guarda de entrada: classifica a intenção da pergunta, mascara dados pessoais e desvia "
                        "pedidos fora do escopo ou de consulta individual, com encaminhamento e sem chamar a LLM.")

    def executar(self, estado: EstadoTarefa) -> Saida:
        r = guardas.verificar_entrada(estado.pergunta)
        com_documento = estado.documento is not None and bool(estado.documento.trechos)
        fixa = None
        verbete = (glossario.verbete(r.pergunta_sanitizada)
                   if _ligada("LEXAI_GLOSSARIO_TRIAGEM") and r.acao in _PODE_SER_DEFINICAO else None)
        if verbete:
            r = replace(r, acao="glossario", sinais=[*r.sinais, f"glossario:{glossario.ancora(verbete['termo'])}"],
                        motivo=f"Definição do glossário ({verbete['termo']}).")
            fixa = glossario.responder(verbete)
        elif r.acao == "consulta_individual" and com_documento:
            # "O que o juiz decidiu sobre a multa do 477?" sem documento é consulta ao processo, que o app não vê.
            # Com o documento enviado, a resposta está no texto dele: segue para a Pesquisa, que busca primeiro nos
            # trechos da pessoa, e cada frase continua precisando de trecho e passando pelo verificador.
            # Conselho ("devo recorrer?") e previsão ("vou ganhar?") têm outras ações e continuam desviados.
            r = replace(r, acao="responder", sinais=[*r.sinais, "pergunta_sobre_documento_enviado"],
                        motivo="Pergunta sobre o documento que a pessoa enviou.")
        elif _ligada("LEXAI_PEDIR_DOCUMENTO") and not com_documento and r.acao in _PODE_SER_DECISAO:
            # Decisão do próprio processo (resultado, pagamento, prazo, intimação, bloqueio, acordo…): pede o
            # documento para ler, com a explicação da situação (worker/evidencia/decisao_processo.py).
            s = decisao_processo.situacao(r.pergunta_sanitizada, individual=r.acao == "consulta_individual")
            if s:
                r = replace(r, acao="consulta_individual",
                            sinais=[*r.sinais, "decisao_do_processo", f"situacao:{s.nome}"],
                            motivo=f"Decisão do próprio processo ({s.nome}): precisa ler o documento.")
                fixa = decisao_processo.responder(s, r.pergunta_sanitizada)
        estado.triagem = DecisaoTriagem(acao=r.acao, pergunta_sanitizada=r.pergunta_sanitizada, sinais=r.sinais,
                                        motivo=r.motivo, resposta_fixa=fixa or RESPOSTAS_FIXAS.get(r.acao))
        estado.consulta = r.pergunta_sanitizada
        destino = "segue para a Pesquisa" if estado.triagem.segue_para_busca else "resposta fixa com encaminhamento"
        return Saida(f"ação '{r.acao}' ({r.motivo}) → {destino}",
                     dict(acao=r.acao, sinais=r.sinais, pergunta_sanitizada=r.pergunta_sanitizada))
