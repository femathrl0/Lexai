import type { Evento } from "./eventos";
import type { DocumentoSessao, FraseEvento } from "./api";

// Inclui uma frase na lista, uma vez só e na ordem de `ordem` (depois de uma reconexão, a mesma frase pode chegar
// de novo, e uma frase pode chegar antes de outra de ordem menor). Devolve a mesma lista se a frase já estava nela.
export function incluirFrase(frases: FraseEvento[], frase: FraseEvento): FraseEvento[] {
  if (frases.some((f) => f.ordem === frase.ordem)) return frases;
  return [...frases, frase].sort((a, b) => a.ordem - b.ordem);
}

// Aplica um evento SSE (contratos/eventos.py) ao estado de um documento em análise.
export function aplicarEventoDocumento(d: DocumentoSessao, ev: Evento): DocumentoSessao {
  switch (ev.tipo) {
    case "status":
      return { ...d, etapaAtual: ev.etapa };
    case "frase": {
      const frases = incluirFrase(d.frases, ev);
      return frases === d.frases ? d : { ...d, frases };
    }
    case "aviso":
      return { ...d, avisos: [...d.avisos, ev] };
    case "erro":
      return { ...d, processando: false, erro: { mensagem: ev.mensagem, o_que_fazer: ev.o_que_fazer } };
    case "concluido":
      return { ...d, processando: false, versoes: ev.versoes ?? {} };
    default:
      return d;
  }
}
