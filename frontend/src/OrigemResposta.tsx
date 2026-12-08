import type { Versoes } from "./eventos";
import { linhasOrigem } from "./origem.js";

export function OrigemResposta({ versoes }: { versoes?: Versoes | null }) {
  const linhas = linhasOrigem(versoes);
  return <details className="response-origin">
    <summary>De onde veio esta resposta</summary>
    {linhas.length ? <dl>{linhas.map(({ rotulo, valor }, i) => <div key={i}>
      <dt>{rotulo}</dt><dd>{valor}</dd>
    </div>)}</dl> : <p>Esta resposta não informou versões de processamento.</p>}
  </details>;
}
