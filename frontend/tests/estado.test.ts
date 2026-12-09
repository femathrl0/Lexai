import { describe, expect, test } from "vitest";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { aplicarEventoDocumento, incluirFrase } from "../src/estado";
import { AvisoLegal, AvisoResposta, ErroResposta } from "../src/Avisos";
import { AVISO_FIXO, type DocumentoSessao, type FraseEvento } from "../src/api";
import type { Evento } from "../src/eventos";

const frase = (ordem: number): FraseEvento =>
  ({ tipo: "frase", ordem, texto: `Frase ${ordem}`, trecho_id: `t${ordem}`, trecho_texto: "Art. 1", fonte: "CLT" });

const documento = (): DocumentoSessao =>
  ({ id: "d1", nome: "a.pdf", enviadoEm: "10:00", guardar: false, etapaAtual: "na_fila", processando: true,
     frases: [], avisos: [] });

const aplicar = (eventos: Evento[], d = documento()) => eventos.reduce(aplicarEventoDocumento, d);

describe("cada tipo de evento (contratos/eventos.py) muda o documento", () => {
  test("status atualiza a etapa", () => {
    expect(aplicar([{ tipo: "status", etapa: "verificando" }]).etapaAtual).toBe("verificando");
  });
  test("frase entra na lista", () => {
    expect(aplicar([frase(0)]).frases).toEqual([frase(0)]);
  });
  test("aviso se acumula sem encerrar", () => {
    const d = aplicar([{ tipo: "aviso", categoria: "sem_fonte", texto: "a" }, { tipo: "aviso", categoria: "recusa", texto: "b" }]);
    expect(d.avisos.map((a) => a.categoria)).toEqual(["sem_fonte", "recusa"]);
    expect(d.processando).toBe(true);
  });
  test("concluido encerra e guarda as versões", () => {
    const d = aplicar([{ tipo: "concluido", versoes: { motor: "integrado" } }]);
    expect(d.processando).toBe(false);
    expect(d.versoes).toEqual({ motor: "integrado" });
  });
  test("erro encerra e guarda a mensagem e o que fazer", () => {
    const d = aplicar([frase(0), { tipo: "erro", mensagem: "Não deu para ler o PDF.", o_que_fazer: "Envie uma foto mais nítida." }]);
    expect(d.processando).toBe(false);
    expect(d.erro).toEqual({ mensagem: "Não deu para ler o PDF.", o_que_fazer: "Envie uma foto mais nítida." });
    expect(d.frases).toHaveLength(1);   // o que já tinha chegado continua na tela
  });
});

describe("frases depois de uma reconexão", () => {
  test("fora de ordem: aparecem na ordem certa", () => {
    expect(aplicar([frase(2), frase(0), frase(1)]).frases.map((f) => f.ordem)).toEqual([0, 2, 1]);   // quebrado de propósito (PR #153): o CI tem de ficar vermelho
  });
  test("repetidas: aparecem uma vez só", () => {
    expect(aplicar([frase(0), frase(1), frase(0), frase(1), frase(2)]).frases.map((f) => f.ordem)).toEqual([0, 1, 2]);
  });
  test("frase repetida não cria estado novo (a tela não redesenha à toa)", () => {
    const d = aplicar([frase(0)]);
    expect(aplicarEventoDocumento(d, frase(0))).toBe(d);
    const lista = [frase(0)];
    expect(incluirFrase(lista, frase(0))).toBe(lista);
  });
});

describe("avisos na tela", () => {
  test("o aviso fixo de limites (RNF06) é renderizado com o texto de explica, não aconselha", () => {
    const html = renderToStaticMarkup(createElement(AvisoLegal));
    expect(html).toContain(AVISO_FIXO);
    expect(html).toContain('aria-label="Limites do Lexai"');
    expect(AVISO_FIXO).toMatch(/explica/);
    expect(AVISO_FIXO).toMatch(/não substitui advogado/);
  });
  test("o erro mostra a mensagem e o que fazer, como alerta", () => {
    const html = renderToStaticMarkup(createElement(ErroResposta, { erro: { mensagem: "Falhou", o_que_fazer: "Tente de novo." } }));
    expect(html).toContain('role="alert"');
    expect(html).toContain("Falhou");
    expect(html).toContain("Tente de novo.");
  });
  test("cada categoria de aviso tem título próprio", () => {
    const titulos = (["incerteza", "sem_fonte", "recusa", "encaminhamento", "nova_foto"] as const).map((categoria) =>
      renderToStaticMarkup(createElement(AvisoResposta, { aviso: { tipo: "aviso", categoria, texto: "x" } })));
    expect(new Set(titulos).size).toBe(5);
    expect(titulos.every((h) => !h.includes(">Aviso<"))).toBe(true);
  });
});
