# 7. Decisões e riscos

## O que é
Os registros de decisão (`docs/decisoes/`) guardam o contexto, a escolha e a alternativa descartada de cada escolha grande, com o número que a sustenta. Esta parte resume as do MLOps e os riscos que continuam abertos.

## Por que é essencial
Em MLOps, a pergunta da banca (ou do próximo mantenedor) é quase sempre "por que assim?". Uma decisão sem número é uma opinião; com número e alternativa, pode ser revista quando o número mudar.

## As decisões do MLOps
| nº | decisão | número que sustenta |
|---|---|---|
| [0017](../../decisoes/0017-motor-em-uso-pelo-portao.md) | O motor em uso é escolhido pelo portão (veto → fonte esperada → NLI → latência) | tabela do portão: rodada real em 08/12 |
| [0018](../../decisoes/0018-mlflow-como-centro.md) | MLflow como centro (execuções, registro, tracing) | cabe no servidor; Grafana e Langfuse custariam serviços a mais |
| [0019](../../decisoes/0019-hospedagem-e-llm-por-api.md) | Servidor só, com a LLM por API e só texto mascarado (fecha a 0012) | custo e limite da API: 09/12 |
| [0020](../../decisoes/0020-juiz-llm-nao-e-portao.md) | O juiz LLM não entra em portão | juiz 0/25, regras 10/25, NLI P/R 0,912 |
| [0021](../../decisoes/0021-gabarito-e-limitacoes.md) | Gabarito = o que já existe, com os limites escritos | 15 demo, 5 regressão, 25 advogado (só reprovações), 105 pares NLI, recall do corpus 0,727 |

Antes delas: 0004 (baselines por tarefa), 0012 (hospedagem, agora fechada), 0014 (Airflow), 0016 (critérios do reranker e da LLM).

## Riscos abertos
| risco | efeito | mitigação |
|---|---|---|
| v3.6 não rodar no M4 (esquemas `lex_*`, `llama3.1:8b`) | motor A sem números reais | entra com respostas gravadas (`--gravadas`); desvio na 0017 |
| Texto das 25 perguntas do advogado não achado | conjunto `advogado` indisponível | advogado só pela meta-avaliação e checagens (0021) |
| Servidor não sair até 09/12 18 h | demo sem URL hospedada | M4 vira a "produção" da demo; desvio na 0019 |
| Limite do plano gratuito da API (429) | avaliação ou demo interrompida | métrica ausente é veto; cache de avaliação; M4 de reserva |
| Memória no servidor (worker + Airflow avaliando) | OOM durante a rodada | `AIRFLOW_MEMORIA`, worker parado durante a avaliação |
| Gabarito pequeno | número que parece mais forte do que é | limites escritos ao lado de cada número (0021) |

## Em 30 s
"Cada escolha grande tem um registro com o número que a sustenta. A mais importante: medimos o juiz LLM contra o advogado, ele concordou 0 de 25 vezes, e por isso nenhuma decisão de produção depende dele. Os riscos que sobram estão listados com a saída de cada um."

## Perguntas difíceis
- *O que vocês fariam com mais tempo?* Anotar respostas boas (para medir sensibilidade, não só especificidade), achar as 25 perguntas do advogado e ter tráfego real para a deriva.
- *Qual decisão vocês mais temem estar errada?* A 0021: o gabarito é pequeno; o portão pega regressão, mas não estima a qualidade em uso.
