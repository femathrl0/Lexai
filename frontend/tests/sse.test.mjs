import assert from "node:assert/strict";
import { test } from "node:test";
import { LeitorSSE } from "../.test-build/sse.js";
import { acompanharSSE, agruparFontes, apagarDadosConta } from "../.test-build/api.js";

test("SSE mantém chunks incompletos, comentários, CRLF e várias linhas data", () => {
  const leitor = new LeitorSSE();
  assert.deepEqual(leitor.receber(": heartbeat\r\n\r\nid: 4\r\nda"), []);
  assert.deepEqual(leitor.receber("ta: linha um\r\ndata: linha dois\r\n\r\n"),
    [{ id: 4, evento: "message", dados: "linha um\nlinha dois" }]);
});

test("reconecta com cursor e entrega cada evento uma vez, inclusive UTF-8 partido", async () => {
  const originalFetch = globalThis.fetch;
  const originalWindow = globalThis.window;
  const timers = [];
  const pedidos = [];
  const recebidos = [];
  let cancelamentos = 0;
  globalThis.window = { setTimeout: (fn) => { timers.push(fn); return timers.length; }, clearTimeout() {} };
  const quadro = (id, ev) => `id: ${id}\ndata: ${JSON.stringify({ seq: id, ...ev })}\n\n`;
  const frase = { tipo: "frase", ordem: 0, texto: "Explicação à pessoa", trecho_id: "t", trecho_texto: "Art. 1", fonte: "CLT" };
  globalThis.fetch = async (url, init) => {
    pedidos.push({ url, init });
    const texto = pedidos.length === 1 ? quadro(1, frase)
      : quadro(1, frase) + quadro(2, { tipo: "concluido", versoes: {} });
    const bytes = new TextEncoder().encode(texto);
    const corte = bytes.indexOf(0xc3) + 1;
    return new Response(new ReadableStream({
      start(c) { c.enqueue(bytes.slice(0, corte)); c.enqueue(bytes.slice(corte)); c.close(); },
      cancel() { cancelamentos++; },
    }));
  };
  try {
    acompanharSSE("documento", "cookie", { onEvento: (ev) => recebidos.push(ev) });
    await new Promise(setImmediate);
    assert.equal(timers.length, 1);
    await timers.shift()();
    assert.equal(recebidos.length, 2);
    assert.equal(recebidos[0].texto, frase.texto);
    assert.match(pedidos[1].url, /desde=1$/);
    assert.equal(pedidos[1].init.headers["Last-Event-ID"], "1");
    assert.equal(timers.length, 0);
  } finally { globalThis.fetch = originalFetch; globalThis.window = originalWindow; }
});

test("respostas vazias esgotam tentativas e encerram carregamento", async () => {
  const originalFetch = globalThis.fetch;
  const originalWindow = globalThis.window;
  const timers = [];
  const erros = [];
  let chamadas = 0;
  globalThis.window = { setTimeout: (fn) => { timers.push(fn); return timers.length; }, clearTimeout() {} };
  globalThis.fetch = async () => { chamadas++; return new Response(""); };
  try {
    acompanharSSE("tarefa", "cookie", { onEvento() {}, onErro: (e) => erros.push(e) });
    await new Promise(setImmediate);
    while (timers.length) await timers.shift()();
    assert.equal(chamadas, 9);
    assert.equal(erros.length, 1);
    assert.match(erros[0], /Conexão interrompida/);
  } finally { globalThis.fetch = originalFetch; globalThis.window = originalWindow; }
});

test("fontes preservam o trecho literal e vinculam as frases", () => {
  const trecho = "**expressão literal**\nArt. 1";
  const frases = [0, 1].map((ordem) => ({ ordem, tipo: "frase", texto: "Explicação", fonte: "CLT",
    trecho_id: "clt-1", trecho_texto: trecho }));
  assert.deepEqual(agruparFontes(frases)[0].ordens, [0, 1]);
  assert.equal(agruparFontes(frases)[0].trecho_texto, trecho);
});


test("somente o 401 identificado como sessão expirada dispara o aviso", async () => {
  const originalFetch = globalThis.fetch;
  const originalWindow = globalThis.window;
  const avisos = [];
  globalThis.window = { dispatchEvent: (e) => avisos.push(e.type) };
  try {
    globalThis.fetch = async () => Response.json({ detail: "Entre na sua conta" }, { status: 401 });
    await assert.rejects(apagarDadosConta("cookie"), /Entre na sua conta/);
    assert.deepEqual(avisos, []);
    globalThis.fetch = async () => new Response("{}", { status: 401, headers: { "X-Lexai-Sessao": "expirada" } });
    await assert.rejects(apagarDadosConta("cookie"));
    assert.deepEqual(avisos, ["lexai:sessao-expirada"]);
    globalThis.fetch = async () => new Response("{}", { status: 202 });
    assert.equal((await apagarDadosConta("cookie")).limpezaPendente, true);
  } finally { globalThis.fetch = originalFetch; globalThis.window = originalWindow; }
});
