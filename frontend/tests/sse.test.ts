import { afterEach, expect, test, vi } from "vitest";
import { LeitorSSE } from "../src/sse";
import { acompanharSSE, agruparFontes, apagarDadosConta } from "../src/api";
import type { Evento } from "../src/eventos";

type Timer = () => unknown;

// `acompanharSSE` usa window.setTimeout para reconectar; os testes disparam cada reconexão à mão.
function janelaFalsa(timers: Timer[], extra: Record<string, unknown> = {}) {
  vi.stubGlobal("window", {
    setTimeout: (fn: Timer) => { timers.push(fn); return timers.length; },
    clearTimeout() {},
    dispatchEvent() { return true; },
    ...extra,
  });
}

function corpo(texto: string, corte?: number) {
  const bytes = new TextEncoder().encode(texto);
  const pedacos = corte === undefined ? [bytes] : [bytes.slice(0, corte), bytes.slice(corte)];
  return new Response(new ReadableStream({ start(c) { pedacos.forEach((p) => c.enqueue(p)); c.close(); } }));
}

const quadro = (id: number, ev: object) => `id: ${id}\ndata: ${JSON.stringify({ seq: id, ...ev })}\n\n`;
const frase = (ordem: number, texto = `Frase ${ordem}`) =>
  ({ tipo: "frase", ordem, texto, trecho_id: "t", trecho_texto: "Art. 1", fonte: "CLT" }) as const;
const esperarMicrotarefas = () => new Promise((r) => setTimeout(r, 0));

afterEach(() => { vi.unstubAllGlobals(); });

test("SSE mantém chunks incompletos, comentários, CRLF e várias linhas data", () => {
  const leitor = new LeitorSSE();
  expect(leitor.receber(": heartbeat\r\n\r\nid: 4\r\nda")).toEqual([]);
  expect(leitor.receber("ta: linha um\r\ndata: linha dois\r\n\r\n"))
    .toEqual([{ id: 4, evento: "message", dados: "linha um\nlinha dois" }]);
});

test("cada tipo de evento do contrato chega ao app como foi publicado", async () => {
  const timers: Timer[] = [];
  janelaFalsa(timers);
  const eventos: Evento[] = [
    { tipo: "status", etapa: "buscando", posicao_fila: null },
    frase(0),
    { tipo: "aviso", categoria: "incerteza", texto: "Confira com um advogado." },
    { tipo: "concluido", versoes: { motor: "integrado" } },
  ];
  vi.stubGlobal("fetch", async () => corpo(eventos.map((ev, i) => quadro(i + 1, ev)).join("")));
  const recebidos: Evento[] = [];
  acompanharSSE("t", "cookie", { onEvento: (ev) => recebidos.push(ev) });
  await vi.waitFor(() => expect(recebidos).toHaveLength(4));
  expect(recebidos.map((e) => e.tipo)).toEqual(["status", "frase", "aviso", "concluido"]);
  expect(recebidos[1]).toMatchObject(frase(0));
  expect(timers).toHaveLength(0);   // "concluido" encerra: não reconecta
});

test("reconecta com cursor e entrega cada evento uma vez, inclusive UTF-8 partido", async () => {
  const timers: Timer[] = [];
  janelaFalsa(timers);
  const pedidos: { url: string; init: RequestInit }[] = [];
  const recebidos: Evento[] = [];
  const f = frase(0, "Explicação à pessoa");
  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    pedidos.push({ url, init });
    const texto = pedidos.length === 1 ? quadro(1, f) : quadro(1, f) + quadro(2, { tipo: "concluido", versoes: {} });
    return corpo(texto, new TextEncoder().encode(texto).indexOf(0xc3) + 1);
  });
  acompanharSSE("documento", "cookie", { onEvento: (ev) => recebidos.push(ev) });
  await vi.waitFor(() => expect(timers).toHaveLength(1));
  await timers.shift()!();
  expect(recebidos).toHaveLength(2);
  expect((recebidos[0] as { texto: string }).texto).toBe(f.texto);
  expect(pedidos[1].url).toMatch(/desde=1$/);
  expect((pedidos[1].init.headers as Record<string, string>)["Last-Event-ID"]).toBe("1");
  expect(timers).toHaveLength(0);
});

test("erro encerra o acompanhamento: nada depois dele chega ao app e não há reconexão", async () => {
  const timers: Timer[] = [];
  janelaFalsa(timers);
  let chamadas = 0;
  vi.stubGlobal("fetch", async () => {
    chamadas++;
    return corpo(quadro(1, frase(0)) + quadro(2, { tipo: "erro", mensagem: "Falhou", o_que_fazer: "Envie de novo." })
      + quadro(3, frase(1)));
  });
  const recebidos: Evento[] = [];
  const erros: string[] = [];
  acompanharSSE("t", "cookie", { onEvento: (ev) => recebidos.push(ev), onErro: (m) => erros.push(m) });
  await vi.waitFor(() => expect(recebidos.at(-1)?.tipo).toBe("erro"));
  await esperarMicrotarefas();
  expect(recebidos.map((e) => e.tipo)).toEqual(["frase", "erro"]);
  expect(recebidos[1]).toMatchObject({ o_que_fazer: "Envie de novo." });
  expect(timers).toHaveLength(0);
  expect(chamadas).toBe(1);
  expect(erros).toEqual([]);      // o erro do worker vai pelo evento; onErro é só para falha de conexão
});

test("respostas vazias esgotam tentativas e encerram carregamento", async () => {
  const timers: Timer[] = [];
  janelaFalsa(timers);
  const erros: string[] = [];
  let chamadas = 0;
  vi.stubGlobal("fetch", async () => { chamadas++; return new Response(""); });
  acompanharSSE("tarefa", "cookie", { onEvento() {}, onErro: (e) => erros.push(e) });
  await vi.waitFor(() => expect(timers).toHaveLength(1));
  while (timers.length) await timers.shift()!();
  expect(chamadas).toBe(9);
  expect(erros).toHaveLength(1);
  expect(erros[0]).toMatch(/Conexão interrompida/);
});

test("fontes preservam o trecho literal e vinculam as frases", () => {
  const trecho = "**expressão literal**\nArt. 1";
  const frases = [0, 1].map((ordem) => ({ ...frase(ordem, "Explicação"), trecho_id: "clt-1", trecho_texto: trecho }));
  expect(agruparFontes(frases)[0].ordens).toEqual([0, 1]);
  expect(agruparFontes(frases)[0].trecho_texto).toBe(trecho);
});

test("somente o 401 identificado como sessão expirada dispara o aviso", async () => {
  const avisos: string[] = [];
  janelaFalsa([], { dispatchEvent: (e: Event) => { avisos.push(e.type); return true; } });
  vi.stubGlobal("fetch", async () => Response.json({ detail: "Entre na sua conta" }, { status: 401 }));
  await expect(apagarDadosConta("cookie")).rejects.toThrow(/Entre na sua conta/);
  expect(avisos).toEqual([]);
  vi.stubGlobal("fetch", async () => new Response("{}", { status: 401, headers: { "X-Lexai-Sessao": "expirada" } }));
  await expect(apagarDadosConta("cookie")).rejects.toThrow();
  expect(avisos).toEqual(["lexai:sessao-expirada"]);
  vi.stubGlobal("fetch", async () => new Response("{}", { status: 202 }));
  expect((await apagarDadosConta("cookie")).limpezaPendente).toBe(true);
});
