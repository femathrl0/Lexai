# 5. Observabilidade

## O que é
Observabilidade é conseguir responder "o que aconteceu nesta resposta?" depois do fato: quanto tempo cada etapa levou, quantos tokens, quantas tentativas, que guardas dispararam, quão fiel ficou. Em LLM, isso costuma ser um **trace** com um **span** por etapa.

## Por que é essencial
Uma resposta lenta ou sem fonte pode vir da busca, do reranker, da LLM ou da validação. Sem rastro por etapa só se vê o sintoma. E a avaliação offline não diz como o sistema se comporta com perguntas reais.

## Como funciona aqui
- **Rastro numérico** (`worker/modelos/rastro.py`): uma `Etapa` por agente (motor B) ou por etapa do serviço (motor A), com ms, tokens, tentativas, nº de trechos, notas do reranker, frases aprovadas e removidas, p(sustenta). O mesmo formato para os dois motores.
- **Sem texto livre (LGPD, RNF01):** `checar_sem_texto` recusa as chaves de `CAMPOS_PROIBIDOS` (`worker/modelos/monitoramento.py`: texto, pergunta, frase, trecho, nome, cpf, usuario_id, email) e **qualquer valor de texto que não tenha cara de identificador** (regex `IDENTIFICADOR`, sem espaço). É uma lista de formatos permitidos: um CPF dentro de uma frase é barrado pelo espaço, sem precisar reconhecer o CPF. Teste `test_texto_livre_e_recusado`.
- **MLflow Tracing:** cada resposta vira um trace no experimento `lexai-respostas`. Com o MLflow fora do ar ou lento, o rastro é descartado em até 3 s e a resposta segue (`test_mlflow_fora_do_ar_nao_derruba`).
- **Resumo no JSONL:** `registrar_resposta` grava o resumo numérico em `dados/output/previsoes/<data>.jsonl`, que a deriva lê (guia 6).
- **Versões:** cada resposta registra o motor e o hash dos prompts (`Versoes`), então toda métrica sabe de que versão veio.
- **Uso da LLM:** tokens, duração e tentativas vêm do cliente (`worker/evidencia/agentes/llm.py`), também na API.

## Métricas
Latência por etapa (p50/p95), tokens por resposta (e custo, `LEXAI_PRECO_POR_MIL_TOKENS`), tentativas da LLM, fração de frases removidas pela Validação, p(sustenta) médio, fração sem fonte.

## Riscos
Vazar dado pessoal no rastro (barrado por formato, testado); o registro derrubar a resposta (nunca levanta exceção); exportação assíncrona perder traces (aceito: é observabilidade, não auditoria).

## Em 30 s
"Cada resposta deixa um trace no MLflow com um span por agente: tempo, tokens, tentativas, guardas e a nota do NLI. Nenhum texto entra: o rastro aceita só números e identificadores, então nem uma frase com CPF passa. Se o MLflow cair, a pessoa recebe a resposta do mesmo jeito."

## Perguntas difíceis
- *Sem o texto, como depurar?* Pelo `tarefa_id` e pelas versões; reproduzir com a mesma versão e o caso gravado. O texto fica no banco do app, com as regras de guarda dele, e não no sistema de observabilidade.
- *Por que não Langfuse?* Dois sistemas de registro e um ClickHouse a mais no servidor (0018).
