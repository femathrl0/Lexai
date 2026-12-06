# 1. Ciclo de vida

## O que é
O ciclo de vida de ML é a volta que um modelo dá entre dados, avaliação, decisão de colocar no ar, operação e volta aos dados quando algo muda. No Lexai, o "modelo" que importa para o usuário é o **motor de resposta** (dois candidatos: `agentes` e `v36`), junto com o **corpus jurídico** que ele consulta.

## Por que é essencial
Sem ciclo, cada troca de corpus, prompt ou modelo vira um evento manual: alguém roda um script, olha um número e decide de cabeça. Não fica registro de por que a versão em uso é a que está no ar, e não há como voltar com segurança. O ciclo transforma isso numa sequência repetível, com uma regra escrita para cada passagem.

## Como funciona aqui
```
corpus novo ──► lexai_corpus ──(Asset corpus)──► lexai_motor ──► em-uso no MLflow ──► worker responde
  ingerir → regressão → aprovação     avaliar os 2 motores → portão →          │  cada resposta: rastro numérico
  da Curadoria → promover → smoke      aprovação do Felipe → promover →         ▼
                                       smoke → (rollback)                lexai_monitoramento (deriva, idade)
prompt mudou ──► lexai_manutencao.checar_prompts ──(Asset prompts)──► lexai_motor     │ alerta
                                                                                     ▼
                                                                    lote de aprendizado ativo → curadoria
```
- Dados: `worker/ingestao/corpus_juridico.py` (versões `candidata` → `em_uso`, regressão de recall).
- Avaliação: `avaliacao/rodar_avaliacao.py`, `avaliacao/portao_motores.py`.
- Registro: `treino/motor_pyfunc.py`, `treino/promover.py` (aliases `candidato`, `aprovado`, `em-uso`, `anterior`).
- Serviço: `worker/motores.py` resolve o motor; `worker/modelos/rastro.py` registra cada resposta.
- Orquestração: `orquestracao/dags/` (5 DAGs) chamando os comandos de `orquestracao/etapas.py`.

## Métricas
Recall do corpus por versão (linha de base 0,727 em 03/12); por motor: erros graves, armadilhas respondidas, taxa de fonte esperada, fidelidade NLI, latência p50, tokens por resposta; em produção: deriva por coluna, fração sem fonte, idade dos modelos.

## Riscos
Um passo pular o anterior (promover sem portão: o `promover` recusa); o ciclo existir só no papel (DAG que nunca rodou: por isso a Fase F roda tudo de verdade no M4); um registro derrubar a resposta (nunca: falha de rastro é descartada).

## Em 30 s
"Quando o corpus ou um prompt muda, o Airflow avalia os dois motores nos mesmos casos, um portão com regra escrita escolhe, eu aprovo na tela, a versão vira `em-uso` no MLflow, um smoke test confere em produção e, se falhar, volta sozinha. Cada resposta gera um rastro só com números, e um DAG diário olha a deriva."

## Perguntas difíceis
- *Onde está o treino?* O motor não é treinado por nós: é composição de modelos prontos (BGE-M3, reranker, NLI, qwen3-8b). O "treino" do ciclo é a troca de corpus e de prompt; os classificadores treinados seguem o `lexai_treino`.
- *Isso é CT (treino contínuo)?* É CD de modelo com gatilho por dados (Asset), nível 1 do Google MLOps; ver o guia 2.
- *E se os dois motores forem ruins?* O portão registra desvio e fica o atual.
