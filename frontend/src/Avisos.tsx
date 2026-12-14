import { useEffect, useRef } from "react";
import { AVISO_FIXO, type AvisoEvento } from "./api";

// Aviso fixo de limites (RNF06): aparece em todas as telas do app.
export function AvisoLegal() {
  const ref = useRef<HTMLElement>(null);
  useEffect(() => {
    const aviso = ref.current;
    if (!aviso) return;
    const ajustar = () => document.documentElement.style.setProperty("--legal-notice-space", `${aviso.getBoundingClientRect().height}px`);
    ajustar();
    const observer = new ResizeObserver(ajustar);
    observer.observe(aviso);
    return () => observer.disconnect();
  }, []);
  return <aside ref={ref} className="legal-notice" aria-label="Limites do Lexai">{AVISO_FIXO}</aside>;
}

export function AvisoResposta({ aviso }: { aviso: AvisoEvento }) {
  const titulos: Record<string, string> = {
    incerteza: "Resposta com incerteza", sem_fonte: "Sem fonte suficiente", recusa: "Não foi possível responder",
    encaminhamento: "Orientação profissional", nova_foto: "Envie uma nova foto",
    definicao: "Glossário", documento: "Envie o documento", ajuda: "Onde pedir ajuda",
  };
  return <div className="response-warning" role="status">
    <strong>{titulos[aviso.categoria] ?? "Aviso"}</strong><p>{aviso.texto}</p>
  </div>;
}

// Erro que encerrou o acompanhamento de uma resposta: o que houve e o que a pessoa pode fazer.
export function ErroResposta({ erro }: { erro: { mensagem: string; o_que_fazer: string } }) {
  return <div className="response-error" role="alert">
    <strong>{erro.mensagem}</strong><p>{erro.o_que_fazer}</p>
  </div>;
}
