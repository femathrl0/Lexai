# 0020 — O juiz LLM não entra em nenhum portão

Data: 06/12/2026 · Felipe (ML, IA e MLOps).

**Contexto.** Na integração da semana 7, um juiz LLM de 27B avaliou 25 respostas do Lexai e **aprovou as 25**. O advogado revisor **reprovou as 25** (`dados/relatorios/integracao/juiz/concordancia_humano_27b.csv` e `diagnostico_especialista_27b.csv`). Um juiz LLM é a saída barata para avaliar respostas longas sem rótulo, mas só vale como avaliador se concordar com o especialista. Antes de deixar qualquer avaliador decidir, a meta-avaliação (`avaliacao/meta_avaliacao.py`, experimento `lexai-meta-avaliacao`) mediu cada um contra o advogado.

**Decisão.** O juiz LLM fica fora do portão entre motores (0017), do portão de fidelidade do CI (`avaliacao/portao_fidelidade.py`) e do `promover`. Decidem só avaliadores com concordância medida (`dados/relatorios/mlops/meta_avaliacao.json`):

| avaliador | contra o quê | resultado |
|---|---|---|
| juiz LLM 27B | 25 reprovações do advogado | **0/25** (concordância 0,0) |
| regras (validador v3, `avaliacao/checagens_advogado.py`) | as mesmas 25 | **10/25** (concordância 0,4) |
| NLI `mDeBERTa-v3-base-mnli-xnli`, limiar 0,55 | 105 pares-ouro | **precisão 0,912, recall 0,912** (6 liberadas falsas, 6 barradas boas) |

As regras pegam 10 de 25, longe de substituir o advogado, mas são reprodutíveis e pegam com certeza os erros graves já vistos (o portão de fidelidade roda no CI e fica vermelho se uma regra ficar cega). As categorias que pedem julgamento jurídico (mecanismo, escopo, precedente, fronteira…) continuam na revisão humana. O juiz pode aparecer em relatório como opinião, nunca como critério. Execução da meta-avaliação no MLflow do M4: _`runs:/…` pendente (08/12)_.

**Alternativa descartada.** Calibrar o prompt do juiz até ele concordar com o advogado. Com 25 casos, todos reprovados, isso seria ajustar o juiz ao gabarito, e não haveria outro conjunto para conferir se o ajuste generaliza. Um avaliador que falha 25 de 25 também não passa a valer por um prompt melhor sem uma medida nova (0016: um juiz LLM acrescenta uma fonte de erro sem rótulo de referência).
