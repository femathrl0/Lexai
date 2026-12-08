export type QuadroSSE = { id?: number; evento: string; dados: string };

// O transporte pode dividir um caractere UTF-8 ou uma linha em qualquer chunk.
export class LeitorSSE {
  private buffer = "";

  receber(texto: string): QuadroSSE[] {
    this.buffer += texto;
    const quadros: QuadroSSE[] = [];
    let separador: RegExpExecArray | null;
    while ((separador = /\r?\n\r?\n/.exec(this.buffer))) {
      const bloco = this.buffer.slice(0, separador.index);
      this.buffer = this.buffer.slice(separador.index + separador[0].length);
      let id: number | undefined;
      let evento = "message";
      const dados: string[] = [];
      for (const linha of bloco.split(/\r?\n/)) {
        if (linha.startsWith(":")) continue;
        const doisPontos = linha.indexOf(":");
        const campo = doisPontos < 0 ? linha : linha.slice(0, doisPontos);
        const valor = doisPontos < 0 ? "" : linha.slice(doisPontos + 1).replace(/^ /, "");
        if (campo === "data") dados.push(valor);
        if (campo === "event") evento = valor;
        if (campo === "id" && /^\d+$/.test(valor)) id = Number(valor);
      }
      if (dados.length) quadros.push({ id, evento, dados: dados.join("\n") });
    }
    return quadros;
  }
}
