import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { OrigemResposta } from "../.test-build/OrigemResposta.js";
import { linhasOrigem } from "../.test-build/origem.js";
import { nomeFonteCatalogo } from "../.test-build/api.js";

test("origem mostra apenas metadados e começa fechada", () => {
  const versoes = { motor: "integrado", indices: { corpus_juridico: "corpus/v4" }, prompt: "explicador/v2",
    prompt_sha256: "a".repeat(64), modelos: { nli: "v3" }, pergunta: "CONTEUDO_PESSOAL_NAO_EXIBIR",
    email: "CONTEUDO_PESSOAL_NAO_EXIBIR", documento: "CONTEUDO_PESSOAL_NAO_EXIBIR" };
  const html = renderToStaticMarkup(createElement(OrigemResposta, { versoes }));
  assert.match(html, /De onde veio esta resposta/);
  assert.match(html, /Corpus jurídico/);
  for (const valor of ["integrado", "corpus/v4", "explicador/v2", "a".repeat(64), "nli", "v3"]) {
    assert.ok(html.includes(valor));
  }
  assert.doesNotMatch(html, /\bopen(?:=|\s|>)/);
  assert.doesNotMatch(html, /CONTEUDO_PESSOAL_NAO_EXIBIR/);
});

test("versões antigas funcionam sem motor nem hash de prompt", () => {
  const linhas = linhasOrigem({ indices: { corpus_juridico: "v1" }, modelos: { leitor: "regras/v1" } });
  assert.equal(linhas.length, 2);
  assert.ok(linhas.every((l) => typeof l.valor === "string"));
  assert.doesNotMatch(renderToStaticMarkup(createElement(OrigemResposta, { versoes: { prompt: "v1" } })), /undefined|null/);
});

test("ausência de versões tem estado vazio e valores inesperados não quebram", () => {
  for (const versoes of [undefined, null, {}, { modelos: { teste: { texto: "NAO_EXIBIR" } }, prompt: {} }]) {
    const html = renderToStaticMarkup(createElement(OrigemResposta, { versoes }));
    assert.match(html, /não informou versões/);
    assert.doesNotMatch(html, /NAO_EXIBIR|\[object Object\]/);
  }
});

test("referências do catálogo mantêm o nome usado no worker", () => {
  assert.equal(nomeFonteCatalogo({ clt: "897-A" }), "CLT, Art. 897-A");
  assert.equal(nomeFonteCatalogo({ sumula: "425" }), "Súmula 425 do TST");
});
