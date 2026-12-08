import type { Evento, Versoes } from "./eventos";
import { LeitorSSE } from "./sse.js";

export type FonteCatalogo = { clt?: string; sumula?: string };
export type PassoCatalogo = { texto: string; fonte: FonteCatalogo };

export type FaseCatalogo = {
  id: string;
  titulo: string;
  resumo: string;
  exige_advogado?: boolean;
  aviso_sumula_425?: string;
  proximos_passos_possiveis?: string[];
  fase?: string | null;
  passos?: PassoCatalogo[];
  aprovado?: boolean;
};

export type ChecklistItem = {
  id?: string;
  titulo?: string;
  fase?: string;
  itens: string[];
  fonte?: FonteCatalogo;
  aprovado?: boolean;
};

export function nomeFonteCatalogo(fonte: FonteCatalogo): string {
  if (fonte.clt) return `CLT, Art. ${fonte.clt}`;
  if (fonte.sumula) return `Súmula ${fonte.sumula} do TST`;
  return "Fonte não informada";
}

export type FraseEvento = Extract<Evento, { tipo: "frase" }>;
export type AvisoEvento = Extract<Evento, { tipo: "aviso" }>;
export const AVISO_FIXO = "O Lexai explica o que o documento diz; não substitui advogado, Defensoria Pública ou o setor de atermação.";

export type FonteAgrupada = {
  id: string;
  fonte: string;
  trecho_texto: string;
  ordens: number[];
};

export type DocumentoSessao = {
  id: string;
  nome: string;
  enviadoEm: string;
  guardar: boolean;
  etapaAtual: string;
  processando: boolean;
  frases: FraseEvento[];
  avisos: AvisoEvento[];
  erro?: { mensagem: string; o_que_fazer: string };
  versoes?: Versoes;
};

export function limparMarkdown(texto: string): string {
  return (texto || "")
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/__(.*?)__/g, "$1")
    .replace(/(^|\s)\*([^*\n]+)\*/g, "$1$2")
    .replace(/[ \t]{2,}/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

export function limparTextoFonte(texto: string): string {
  const limpo = limparMarkdown(texto);
  const m = limpo.match(/^(Art\.?\s*\d+[\wº°.-]*)\s+([\s\S]+?)\s+\1$/i);
  if (m) {
    return `${m[1]} ${m[2]}`.trim();
  }
  return limpo;
}

export function agruparFontes(frases: FraseEvento[]): FonteAgrupada[] {
  const mapa = new Map<string, FonteAgrupada>();
  for (const f of frases) {
    const chave = f.trecho_id || f.fonte;
    const existente = mapa.get(chave);
    if (existente) {
      existente.ordens.push(f.ordem);
    } else {
      mapa.set(chave, {
        id: chave,
        fonte: f.fonte,
        trecho_texto: f.trecho_texto,
        ordens: [f.ordem],
      });
    }
  }
  return Array.from(mapa.values());
}

export function traduzirEtapa(etapa: string): string {
  const mapa: Record<string, string> = {
    na_fila: "Na fila para análise...",
    lendo: "Lendo o documento (PDF/OCR)...",
    classificando: "Organizando os trechos do documento...",
    buscando: "Buscando nas fontes jurídicas...",
    escrevendo: "Redigindo explicação em linguagem simples...",
    verificando: "Conferindo cada frase com as fontes...",
  };
  return mapa[etapa] ?? `Processando (${etapa})...`;
}

function headersAuth(token: string): HeadersInit {
  return token && token !== "cookie" ? { Authorization: `Bearer ${token}` } : {};
}

async function fetchSessao(url: string, init?: RequestInit): Promise<Response> {
  const resposta = await fetch(url, { ...init, credentials: "same-origin" });
  if (resposta.status === 401 && resposta.headers.get("X-Lexai-Sessao") === "expirada") {
    window.dispatchEvent(new Event("lexai:sessao-expirada"));
  }
  return resposta;
}

export async function lerTermos(): Promise<{ versao: string; texto: string }> {
  const r = await fetch("/api/auth/termos");
  if (!r.ok) throw new Error("Não foi possível carregar o aviso de privacidade.");
  return r.json();
}

export async function iniciarVisitante(versao: string): Promise<{ expira_em: string }> {
  const r = await fetch("/api/auth/visitante", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ termos_versao: versao }),
  });
  if (!r.ok) {
    const d = await r.json().catch(() => ({}));
    throw new Error(d.detail ?? "Não foi possível iniciar a sessão de visitante.");
  }
  return r.json();
}

export async function autenticar(
  modo: "login" | "registrar",
  email: string,
  senha: string,
  termosVersao?: string,
): Promise<{ conta_id: string; access_token: string; expira_em: string }> {
  const rota = modo === "login" ? "/api/auth/login" : "/api/auth/registrar";
  const r = await fetch(rota, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, senha, termos_versao: termosVersao }),
  });
  const dados = await r.json().catch(() => ({}));
  if (!r.ok) {
    throw new Error(dados.detail ?? "Não foi possível autenticar.");
  }
  return { ...dados, access_token: "cookie" };
}

export async function sairSessao(token: string): Promise<void> {
  const r = await fetch("/api/auth/logout", { method: "POST", headers: headersAuth(token) });
  if (!r.ok) throw new Error("Não foi possível encerrar a sessão. Tente novamente.");
}

export async function apagarDadosConta(token: string): Promise<{ limpezaPendente: boolean }> {
  const r = await fetchSessao("/api/conta/meus-dados", { method: "DELETE", headers: headersAuth(token) });
  if (!r.ok) {
    const dados = await r.json().catch(() => ({}));
    throw new Error(dados.detail ?? "Não foi possível apagar os dados.");
  }
  return { limpezaPendente: r.status === 202 };
}

export async function carregarFases(): Promise<FaseCatalogo[]> {
  const r = await fetch("/api/catalogo/fases");
  if (!r.ok) return [];
  const d = await r.json().catch(() => ({}));
  return Array.isArray(d?.fases) ? d.fases : [];
}

export async function carregarChecklists(): Promise<ChecklistItem[]> {
  const r = await fetch("/api/catalogo/checklists");
  if (!r.ok) return [];
  const d = await r.json().catch(() => ({}));
  return Array.isArray(d?.por_pedido) ? d.por_pedido : [];
}

export async function enviarDocumentoApi(
  arquivo: File,
  guardar: boolean,
  token: string,
): Promise<{ tarefa_id: string; aviso: string }> {
  const corpo = new FormData();
  corpo.append("arquivo", arquivo);
  corpo.append("guardar", String(guardar));
  const r = await fetchSessao("/api/tarefas/documentos", {
    method: "POST",
    headers: headersAuth(token),
    body: corpo,
  });
  const dados = await r.json().catch(() => ({}));
  if (!r.ok) {
    throw new Error(dados.detail ?? "Falha ao enviar o documento.");
  }
  return dados;
}

export async function enviarPerguntaApi(
  pergunta: string,
  token: string,
  documentoId?: string | null,
): Promise<{ tarefa_id: string; aviso: string }> {
  const r = await fetchSessao("/api/tarefas/perguntas", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...headersAuth(token) },
    body: JSON.stringify({ pergunta, documento_id: documentoId ?? null }),
  });
  const dados = await r.json().catch(() => ({}));
  if (!r.ok) {
    throw new Error(dados.detail ?? "Falha ao enviar a pergunta.");
  }
  return dados;
}

export function acompanharSSE(
  tarefaId: string,
  token: string,
  callbacks: {
    onEvento: (ev: Evento) => void;
    onErro?: (mensagem: string) => void;
  },
): () => void {
  let ultimoOrdem = -1;
  let encerrado = false;
  let cancelado = false;
  let tentativas = 0;
  let timer: number | undefined;
  let controller = new AbortController();

  const reconectar = () => {
    if (cancelado || encerrado) return;
    if (tentativas >= 8) {
      encerrado = true;
      callbacks.onErro?.("Conexão interrompida ao acompanhar a resposta. Tente novamente; os trechos já recebidos foram mantidos.");
      return;
    }
    tentativas += 1;
    timer = window.setTimeout(conectar, 1500);
  };

  const conectar = async () => {
    if (encerrado || cancelado) return;
    controller = new AbortController();
    let reader: ReadableStreamDefaultReader<Uint8Array> | undefined;
    try {
      const resp = await fetchSessao(`/api/tarefas/${tarefaId}/eventos?desde=${ultimoOrdem}`, {
        headers: { Accept: "text/event-stream", ...headersAuth(token),
          ...(ultimoOrdem >= 0 ? { "Last-Event-ID": String(ultimoOrdem) } : {}) },
        signal: controller.signal,
      });
      if (!resp.ok || !resp.body) {
        if (resp.status >= 400 && resp.status < 500) {
          const err = await resp.json().catch(() => ({}));
          encerrado = true;
          callbacks.onErro?.(err.detail ?? "Não foi possível acompanhar esta tarefa.");
          return;
        }
        throw new Error(`HTTP ${resp.status}`);
      }

      reader = resp.body.getReader();
      const decoder = new TextDecoder("utf-8");
      const sse = new LeitorSSE();

      while (!encerrado && !cancelado) {
        const { done, value } = await reader.read();
        if (done) break;
        for (const quadro of sse.receber(decoder.decode(value, { stream: true }))) {
          if (quadro.evento === "sessao_expirada") {
            encerrado = true;
            window.dispatchEvent(new Event("lexai:sessao-expirada"));
            return;
          }
          const ev = JSON.parse(quadro.dados) as Evento & { seq?: number };
          // O cursor numera todos os eventos, inclusive avisos e status; Frase.ordem numera só frases.
          const seq = quadro.id ?? ev.seq;
          if (typeof seq === "number") {
            if (seq <= ultimoOrdem) continue;
            ultimoOrdem = seq;
          }
          tentativas = 0;
          callbacks.onEvento(ev);
          if (ev.tipo === "concluido" || ev.tipo === "erro") {
            encerrado = true;
            return;
          }
        }
      }

      reconectar();
    } catch {
      reconectar();
    } finally {
      await reader?.cancel().catch(() => {});
      reader?.releaseLock();
    }
  };

  void conectar();

  return () => {
    cancelado = true;
    if (timer !== undefined) window.clearTimeout(timer);
    controller.abort();
  };
}
