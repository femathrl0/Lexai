from __future__ import annotations

import os
from dataclasses import replace

from contratos.agentes import DecisaoTriagem, EstadoTarefa
from worker.evidencia import casos_sensiveis as cs
from worker.evidencia import guardas
from worker.evidencia.explicador import RESPOSTAS_FIXAS

from .base import Agente, Saida


def casos_sensiveis_ligados() -> bool:
    """LEXAI_CASOS_SENSIVEIS=1 liga o encaminhamento dos casos sensíveis (docs/contribuicoes/casos-sensiveis.md)."""
    return os.getenv("LEXAI_CASOS_SENSIVEIS", "0").strip() == "1"


class AgenteTriagem(Agente):
    nome = "triagem"
    responsabilidade = ("Guarda de entrada: classifica a intenção da pergunta, mascara dados pessoais e desvia "
                        "pedidos fora do escopo ou de consulta individual, com encaminhamento e sem chamar a LLM.")

    def executar(self, estado: EstadoTarefa) -> Saida:
        r = guardas.verificar_entrada(estado.pergunta)
        ligado = casos_sensiveis_ligados()
        risco = cs.risco_imediato(estado.pergunta) if ligado else None
        if risco:
            # Ideação suicida ou violência: canais de emergência na hora, antes de qualquer outra regra, sem busca e
            # sem LLM. O tipo do risco não vai para o motivo nem para o rastro (dado de saúde, LGPD art. 11).
            estado.triagem = DecisaoTriagem(acao="risco_imediato", pergunta_sanitizada=r.pergunta_sanitizada,
                                            motivo="Caso sensível: canais de ajuda.",
                                            resposta_fixa=cs.resposta_de_risco(risco))
            estado.consulta = None
            return Saida("ação 'risco_imediato' → resposta fixa com os canais de ajuda", dict(acao="risco_imediato"))
        casos = cs.casos_graves(estado.pergunta) if ligado else []
        if r.acao == "consulta_individual" and estado.documento is not None and estado.documento.trechos:
            # "O que o juiz decidiu sobre a multa do 477?" sem documento é consulta ao processo, que o app não vê.
            # Com o documento enviado, a resposta está no texto dele: segue para a Pesquisa, que busca primeiro nos
            # trechos da pessoa, e cada frase continua precisando de trecho e passando pelo verificador.
            # Conselho ("devo recorrer?") e previsão ("vou ganhar?") têm outras ações e continuam desviados.
            r = replace(r, acao="responder", sinais=[*r.sinais, "pergunta_sobre_documento_enviado"],
                        motivo="Pergunta sobre o documento que a pessoa enviou.")
        # Casos graves (trabalho escravo, infantil, assédio sexual, acidente) seguem a rota normal e ganham os canais
        # oficiais no fim da resposta; o tipo fica só em `casos_sensiveis`, que não é gravado.
        estado.triagem = DecisaoTriagem(acao=r.acao, pergunta_sanitizada=r.pergunta_sanitizada, sinais=r.sinais,
                                        motivo=r.motivo, resposta_fixa=RESPOSTAS_FIXAS.get(r.acao),
                                        casos_sensiveis=casos, encaminhamento=cs.encaminhamento(casos))
        estado.consulta = r.pergunta_sanitizada
        destino = "segue para a Pesquisa" if estado.triagem.segue_para_busca else "resposta fixa com encaminhamento"
        return Saida(f"ação '{r.acao}' ({r.motivo}) → {destino}",
                     dict(acao=r.acao, sinais=r.sinais, pergunta_sanitizada=r.pergunta_sanitizada))
