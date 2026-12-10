# Custos do Lexai em produção

Levantado em 10/12/2026. Preços de tabela, em dólar, sem impostos e sem créditos. Cada linha diz de onde veio.

## Custo por pergunta (LLM)

Tokens medidos nos traces do MLflow (experimento `lexai-respostas`) das duas perguntas feitas em produção em 10/12,
somando as chamadas da Análise e da Comunicação:

| Pergunta | Entrada | Saída | Custo (Qwen3 32B) |
|---|---|---|---|
| Trace `tr-75020bc4…` | 4.191 | 446 | US$ 0,00046 |
| Trace `tr-853c9a9b…` | 4.141 | 320 | US$ 0,00042 |

Preço do `qwen/qwen3-32b` no OpenRouter (`https://openrouter.ai/api/v1/models`, 10/12): US$ 0,08 por milhão de tokens
de entrada e US$ 0,28 por milhão de saída. Com as duas retentativas do Validador (reescrita e nova busca), o pior caso
dobra: **menos de US$ 0,001 por pergunta**. Mil perguntas por mês custam menos de US$ 1 de LLM.

## Infraestrutura

| Item | Preço | Por mês (730 h) | Origem |
|---|---|---|---|
| VM Azure `Standard_D4as_v4` (4 vCPU, 16 GB), eastus, Linux | US$ 0,192/h | US$ 140 | API de preços da Azure (`prices.azure.com`), 10/12 |
| A mesma VM, Spot | US$ 0,040/h | US$ 30 | idem |
| AWS `t4g.xlarge` (plano B) | cerca de US$ 0,13/h | cerca de US$ 95 | `docs/deploy.md` |
| GPU para hospedar o LLM (Azure `NC24ads_A100_v4`, Linux) | US$ 3,673/h | US$ 2.681 | API de preços da Azure, 10/12 |

Hoje a VM fica ligada direto até a banca (cerca de US$ 4,60 por dia, coberto pelos créditos). Depois, o desligamento
automático diário volta. O disco e a saída de rede não estão somados.

## Construir × comprar

| Peça | Decisão | Por quê |
|---|---|---|
| Geração de texto (LLM) | **Comprar** por API | US$ 0,0005 por pergunta contra US$ 2.681 por mês de GPU: só compensa hospedar acima de cerca de 5,8 milhões de perguntas por mês |
| Busca, reranker, verificador NLI, regras de tipo e fase | **Construir** (modelos abertos na CPU da VM) | é o que dá a fonte de cada frase e a recusa correta; nenhum serviço pronto entrega isso para o processo da pessoa |
| Orquestração, registro, monitoramento | **Usar aberto** (Airflow, MLflow, Evidently) | sem licença; rodam na mesma VM |

Comparação de modelo comprado maior, mesmo volume de tokens (OpenRouter, 10/12): `anthropic/claude-sonnet-5.5` a
US$ 2/US$ 10 por milhão sairia US$ 0,0128 por pergunta, cerca de 28 vezes o Qwen3 32B. Um modelo mais caro não muda o que o verificador
exige de cada frase.
