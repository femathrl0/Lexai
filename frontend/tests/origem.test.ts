import { expect, test } from "vitest";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { OrigemResposta } from "../src/OrigemResposta";
import { linhasOrigem } from "../src/origem";
import { nomeFonteCatalogo } from "../src/api";

// Valores fora do tipo de propósito: o componente recebe o que o backend mandar.
const origem = (versoes: unknown) => renderToStaticMarkup(createElement(OrigemResposta, { versoes } as never));

test("origem mostra apenas metadados e começa fechada", () => {
  const versoes = { motor: "integrado", indices: { corpus_juridico: "corpus/v4" }, prompt: "explicador/v2",
    prompt_sha256: "a".repeat(64), modelos: { nli: "v3" }, pergunta: "CONTEUDO_PESSOAL_NAO_EXIBIR",
    email: "CONTEUDO_PESSOAL_NAO_EXIBIR", documento: "CONTEUDO_PESSOAL_NAO_EXIBIR" };
  const html = origem(versoes);
  expect(html).toMatch(/De onde veio esta resposta/);
  expect(html).toMatch(/Corpus jurídico/);
  for (const valor of ["integrado", "corpus/v4", "explicador/v2", "a".repeat(64), "nli", "v3"]) {
    expect(html).toContain(valor);
  }
  expect(html).not.toMatch(/\bopen(?:=|\s|>)/);
  expect(html).not.toMatch(/CONTEUDO_PESSOAL_NAO_EXIBIR/);
});

test("versões antigas funcionam sem motor nem hash de prompt", () => {
  const linhas = linhasOrigem({ indices: { corpus_juridico: "v1" }, modelos: { leitor: "regras/v1" } });
  expect(linhas).toHaveLength(2);
  expect(linhas.every((l) => typeof l.valor === "string")).toBe(true);
  expect(origem({ prompt: "v1" })).not.toMatch(/undefined|null/);
});

test("ausência de versões tem estado vazio e valores inesperados não quebram", () => {
  for (const versoes of [undefined, null, {}, { modelos: { teste: { texto: "NAO_EXIBIR" } }, prompt: {} }]) {
    const html = origem(versoes);
    expect(html).toMatch(/não informou versões/);
    expect(html).not.toMatch(/NAO_EXIBIR|\[object Object\]/);
  }
});

test("referências do catálogo mantêm o nome usado no worker", () => {
  expect(nomeFonteCatalogo({ clt: "897-A" })).toBe("CLT, Art. 897-A");
  expect(nomeFonteCatalogo({ sumula: "425" })).toBe("Súmula 425 do TST");
});
