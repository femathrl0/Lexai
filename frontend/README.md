# Frontend do Lexai

Vite + React + TypeScript. Para rodar em desenvolvimento: `npm install` e `npm run dev` (o `/api` vai para o backend em
`127.0.0.1:8000`).

## Testes

`npm test` roda os testes com o [Vitest](https://vitest.dev/) (pasta `tests/`), em Node, sem navegador. O CI
(`.github/workflows/ci.yml`, job "Build do frontend") roda `npm test` antes do build, e um teste quebrado deixa o CI
vermelho. Para acompanhar enquanto edita: `npx vitest`.

O que os testes cobrem:

- **Eventos da resposta** (`tests/sse.test.ts`, `tests/estado.test.ts`): cada tipo de evento do contrato
  `contratos/eventos.py` (`status`, `frase`, `aviso`, `concluido`, `erro`) chega ao app e muda a tela como deve; a
  leitura do SSE aguenta pedaços partidos (inclusive no meio de um caractere UTF-8), comentários e CRLF; depois de uma
  reconexão, com o cursor `desde`/`Last-Event-ID`, cada frase aparece uma vez só e na ordem de `ordem`, mesmo que chegue
  repetida ou fora de ordem; um `erro` encerra o acompanhamento, não reconecta e mostra a mensagem e o "o que fazer".
- **Aviso fixo** (RNF06): o texto "explica, não substitui advogado" é renderizado como aviso de limites.
- **De onde veio esta resposta** (`tests/origem.test.ts`): mostra só metadados de versão, nunca dado pessoal.
- **Sessão**: só o 401 marcado como sessão expirada avisa a tela.

A lógica testada fica fora do `App.tsx`, em módulos pequenos: `src/sse.ts` (leitura do SSE), `src/api.ts`
(acompanhamento e reconexão), `src/estado.ts` (como cada evento muda o documento) e `src/Avisos.tsx` (aviso fixo, avisos
e erro).
