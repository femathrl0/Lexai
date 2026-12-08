# 6. Monitoramento e deriva

## O que é
**Deriva** é a distribuição dos dados em uso se afastar da distribuição em que o modelo foi validado (documentos maiores, outro tipo de pergunta, mais abstenção). **Monitoramento** é olhar isso de forma contínua e agir quando passa de um limite.

## Por que é essencial
O modelo não avisa quando piora: a lei muda, o formato do PJe muda, os usuários perguntam outra coisa. Sem rótulo em produção, a deriva das entradas e da confiança é o primeiro sinal disponível.

## Como funciona aqui
- **Evidently** (`treino/deriva.py`): compara o log de previsões do worker (`dados/output/previsoes/*.jsonl`, só números) com referências versionadas no Git (`avaliacao/monitoramento/referencia.csv` para documentos; `referencia_respostas.csv`, gravada pelo avaliador na rodada do M4, para respostas). Teste K-S / qui-quadrado por coluna.
- **Alerta** (código de saída 2): metade ou mais das colunas com deriva, ou abstenção (documentos) / fração sem fonte (respostas) subindo mais de 10 pontos.
- **Idade dos modelos** (`treino/idade_modelos.py`, ML Test Score Mo4): data da versão `em-uso` no MLflow ou do sufixo `@AAAA-MM-DD` do fixado; alerta acima de 90 dias; sem data vai para `sem_data`, em vez de sumir.
- **DAG `lexai_monitoramento`** (diário, 6 h de Brasília): `relatorio_deriva` → `houve_alerta` (curto-circuito) → `lote_aprendizado_ativo`; em paralelo, `idade_modelos`. O DAG aceita os códigos 0 e 2 (alerta não é falha).
- **Aprendizado ativo** (`treino/aprendizado_ativo.py`): com alerta, separa o lote de menor confiança para a curadoria anotar.

## Métricas
Nº de colunas com deriva, p-valores por coluna, taxa de abstenção, fração de respostas sem fonte, idade em dias de cada modelo em uso.

## Riscos
Pouco tráfego real até a demo (a deriva em tráfego real é o primeiro corte do desenho); alarme falso com amostra pequena; referência desatualizada depois de uma promoção (o avaliador regrava a referência de respostas).

## Em 30 s
"Todo dia o Airflow compara as estatísticas das respostas e dos documentos recentes com uma referência, usando o Evidently. Se metade das colunas mudou ou subiu a fração sem fonte, sai um alerta e o lote de menor confiança vai para anotação. Também alertamos se um modelo em uso passou de 90 dias sem revalidação."

## Perguntas difíceis
- *Deriva sem rótulo diz que o modelo piorou?* Não; diz que o mundo mudou. É o gatilho para reavaliar, não a prova de piora.
- *Por que 90 dias?* Lei e jurisprudência mudam devagar e sem aviso; é um prazo de revalidação, ajustável (`--limite-dias`).
