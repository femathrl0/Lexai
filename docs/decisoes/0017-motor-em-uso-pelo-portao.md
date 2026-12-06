# 0017 — O motor em uso é escolhido pelo portão entre motores

Data: 06/12/2026 · Felipe (ML, IA e MLOps). **Status: regra decidida; o resultado da primeira rodada real fica para o M4 (08/12).**

**Contexto.** O Lexai tem dois motores de resposta com o mesmo contrato de eventos: **B, os nossos agentes** (`agentes`: Triagem → Pesquisa → Análise → Comunicação → Validação), em uso desde a semana 7, e **A, o v3.6 da Laysa** (`v36`: busca em 3 fontes com reranker, geração em duas etapas, guardas v3, fallback). Até 03/12 a escolha entre eles não tinha regra: o motor B estava em uso porque era o que rodava. O MVP do MLOps (desenho de 03/12) é ter os dois atrás de uma chave e escolher o que fica no ar com uma medida registrada, e não por preferência.

**Decisão.** O motor em uso é o alias `em-uso` do modelo `lexai-motor` no MLflow, e só muda depois do portão entre motores (`avaliacao/portao_motores.py`), com a aprovação humana do Felipe no DAG `lexai_motor`. O worker resolve a chave nesta ordem: alias `em-uso` → `worker/modelos/em_uso.yml` (fixado) → `LEXAI_MOTOR` → `agentes` (`worker/motores.py`). A regra do portão é aplicada em ordem:

1. **Veto:** qualquer erro grave no conjunto `regressao` (os 5 erros graves já achados, `avaliacao/regressao_fidelidade/casos.jsonl`), qualquer armadilha respondida no conjunto `demo` (5 das 15 perguntas devem ser recusadas ou encaminhadas), qualquer caso que falhou e qualquer métrica ausente. Métrica ausente é veto, e não vitória por omissão: um motor que caiu no meio da avaliação (limite 429 da API, exceção) não ganha por ter menos erros contados.
2. Entre os que passam, vence a **maior taxa de fonte esperada**, depois a **maior fidelidade NLI**. A **latência só desempata**.
3. **Se nenhum passa, fica o atual (`agentes`)** e a execução `portao-<data>` sai com a tag `portao=desvio`. O desvio é uma decisão registrada, não um erro.

O juiz LLM não entra no portão (decisão 0020). Promover exige uma execução de portão aprovada (`treino/promover.py`, `verificar_portao`); o smoke test depois da promoção reprovado dispara o rollback, que volta ao `anterior` ou, na primeira promoção, remove o `em-uso` e o worker cai no fixado.

### Resultado da rodada (preencher no M4, 08/12)

| motor | erros graves (regressão) | armadilhas respondidas | fonte esperada | fidelidade NLI | latência p50 | execução |
|---|---|---|---|---|---|---|
| agentes | _pendente_ | _pendente_ | _pendente_ | _pendente_ | _pendente_ | `runs:/…` |
| v36 | _pendente_ | _pendente_ | _pendente_ | _pendente_ | _pendente_ | `runs:/…` |

Decisão do portão: _pendente_ (`runs:/…`). Desvios da Tarefa 23 (llama3.1:8b ausente → `fallback=None`; v3.6 só com respostas gravadas): _registrar aqui se acontecerem_.

**Alternativa descartada.** Média ponderada das métricas, ou "o mais rápido que não erra muito". A média deixa um motor com um erro grave ganhar por ser melhor no resto, e erro grave é o que este produto não pode cometer (decisões 0004 e 0016). A latência importa para a demo, mas não pode comprar fidelidade.
