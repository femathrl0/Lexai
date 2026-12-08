import type { Versoes } from "./eventos";

export function linhasOrigem(versoes?: Versoes | null): { rotulo: string; valor: string }[] {
  const linhas: { rotulo: string; valor: string }[] = [];
  if (!versoes || typeof versoes !== "object") return linhas;
  const adicionar = (rotulo: string, valor: unknown) => {
    if (typeof valor === "string" && valor.trim()) linhas.push({ rotulo, valor });
  };
  adicionar("Motor", versoes.motor);
  if (versoes.indices && typeof versoes.indices === "object") {
    for (const [nome, versao] of Object.entries(versoes.indices)) {
      adicionar(nome === "corpus_juridico" ? "Corpus jurídico" : `Índice: ${nome}`, versao);
    }
  }
  adicionar("Prompt", versoes.prompt);
  adicionar("SHA-256 do prompt", versoes.prompt_sha256);
  if (versoes.modelos && typeof versoes.modelos === "object") {
    for (const [nome, versao] of Object.entries(versoes.modelos)) adicionar(`Modelo: ${nome}`, versao);
  }
  return linhas;
}
