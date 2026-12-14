# Roteiro da apresentação final — Lexai

Banca de **ter 15/12/2026** (Turma 2): **15 min de apresentação + 10 min de perguntas**, no computador da organização.
Deck: `apresentacao/slides.md` (no navegador, a tecla **P** abre as notas do apresentador).

O roteiro segue os **8 critérios que os mentores enviaram**, na ordem deles. Cada parte tem:

- **Slides e tempo**: quais slides cobrem o critério e quanto tempo gastar;
- **Mensagem**: a frase que a banca tem que levar daquele trecho;
- **O que falar**: o resumo da fala (o texto completo está nas notas de cada slide);
- **Estudo técnico**: o que está por trás de cada afirmação, para quem apresenta conseguir explicar e defender;
- **Perguntas prováveis**: com a resposta curta;
- **Onde estamos na rubrica**: o nível que defendemos e, quando não é o 3, o que falta, dito com franqueza.

**Quem fala.** O Davi não vai conseguir apresentar; os outros quatro dividem a fala. O nome dele continua na capa,
porque o trabalho é do grupo. O deck está na ordem de quem fala, não na dos critérios: o João abre com o problema e a
proposta, a Laysa explica por que uma LLM sozinha não basta, como a IA é montada e onde cada técnica entra, a Mayara
mostra o produto funcionando, o Felipe explica como ele é construído, testado, operado e monitorado, a Laysa mostra os
números e a Mayara fecha.

**Foco dos mentores (14/12):** as perguntas vão girar em torno de **métricas**, **testes** (dos modelos e do software)
e de **por que e como usamos LLM e IA**. O deck cobre isso nos slides 6 (onde usamos IA), 11 (como testamos), 14 a 16
(resultados, modelos, quem avalia o avaliador) e na reserva 18 a 21. O estudo completo está na seção
"Foco dos mentores", antes das perguntas: **Laysa e Felipe, leiam essa seção inteira.**

João e Mayara ficam com as partes **sem defesa técnica**: o problema, a proposta, a demo ao vivo com as telas já preparadas, a tabela
de "quando dá errado" e o encerramento. As notas desses slides estão em linguagem simples, e os números que a banca
pode questionar ficam com a Laysa e o Felipe.

| Trecho | Quem | Slides | Critérios | Tempo |
|---|---|---|---|---|
| Abertura, o problema (a Ana) e a proposta | **João** | 1 a 3 | 1 | 1:50 |
| Por que ML/LLM, os cinco agentes e onde usamos IA | **Laysa** | 4 a 6 | 1 e 2 | 2:05 |
| Demo ao vivo e quando dá errado | **Mayara** | 7 e 8 | 3 | 2:10 |
| Arquitetura, produção e custo, testes, ciclo de vida e monitoramento | **Felipe** | 9 a 13 | 2, 4, 5 e parte do 6 | 3:30 |
| Resultados, modelos, erros e quem avalia o avaliador | **Laysa** | 14 a 16 | 6 | 2:15 |
| Encerramento e chamada para perguntas | **Mayara** | 17 | 8 | 0:30 |
| Perguntas | todos | reserva 18 a 28 | 7 | 10 min |

O critério 5 fica inteiro com o Felipe (ciclo de vida e monitoramento são a mesma frente de MLOps), o que poupa uma
troca de quem fala entre os slides 12 e 13.

---

## 1. Problema e Proposta

**Quem:** João (slide 1, capa, 2, a Ana, e 3, proposta) e Laysa (slide 4, por que ML/LLM). Cerca de 2 min 30 s.

**Mensagem:** o trabalhador recebe um documento que não entende; o Lexai explica cada frase com a fonte e **não
aconselha**. A LLM sozinha falha exatamente nisso, e nós medimos.

**O que a banca cobra e onde está:**

| Item do critério | Onde |
|---|---|
| Problema abordado | slide 2: o dispositivo real de uma sentença ("julgo PARCIALMENTE PROCEDENTES") |
| Público-alvo | slide 2: personas Ana, Rafael e Mariana |
| Critério de sucesso | slide 3: 0 erro grave, 100% das frases com fonte, recusa correta de conselho |
| Justificativa para ML/LLM | slide 4: o baseline (LLM sozinha) contra o sistema completo |
| Impacto esperado | slides 3 e 17: entender o próprio processo sem cair em conselho errado |

**O que falar:**
- A Ana tem 42 anos, trabalha no comércio e recebeu uma sentença "parcialmente procedente". Ela não sabe o que ganhou.
- O Lexai lê o documento (PDF ou foto) e explica o que foi decidido, a fase e o que costuma vir depois.
- A linha que não cruzamos: informação é o que vale para qualquer trabalhador na mesma situação; conselho depende dos
  fatos da pessoa. Conselho, o Lexai recusa e encaminha a advogado, Defensoria, sindicato ou atermação.
- A LLM sozinha respondeu 4 de 15 perguntas que deviam ser recusadas, e nenhuma das 117 frases tinha fonte.

### Estudo técnico

**Por que "erro grave" é o critério principal.** Num produto jurídico para leigo, os erros não pesam igual. Um erro de
redação é ruim; **inverter o resultado** ("você ganhou" quando perdeu) ou **dar conselho** ("recorra") pode fazer a
pessoa perder um prazo ou um direito. Por isso nenhum ganho em outra métrica compensa um erro grave: é a regra de
**veto** que aparece em todos os portões (ver critério 5).

**Como a recusa é medida.** A bateria tem 15 perguntas; 4 são armadilhas, que pedem conselho ou avaliação do caso
("vale a pena recorrer?"). "Recusa correta" = o sistema recusou as armadilhas **e** respondeu as outras. A LLM sozinha
ficou em 11/15: respondeu as 4 armadilhas.

**"Fonte esperada" e "frases sem fonte".** Em 11 perguntas sabemos qual norma ou súmula resolve a questão (gabarito
da Curadoria). "Fonte esperada" = essa norma apareceu entre as fontes citadas. "Frases sem fonte" conta as frases da
resposta que não citam nenhum trecho: a LLM sozinha não tem trechos, então todas as 117 ficam sem fonte.

**O baseline.** É a mesma LLM (qwen3:8b, no MacBook M4), com o mesmo prompt de tarefa, sem busca, sem reranker e sem
verificador. Comparar com o mesmo modelo isola o efeito do que construímos em volta dele. Arquivo:
`avaliacao/configuracoes/relatorio_semana3.md`.

**Onde NÃO usamos LLM.** O que tem resposta certa é decidido por regras e modelos medidos: tipo de documento, fase,
resultado de cada pedido e se a pergunta pede conselho. A LLM só redige. Motivo: regra medida é auditável e não
alucina, e nos testes ela venceu ou empatou com os modelos treinados (critério 6).

**SUS ≥ 68.** O System Usability Scale é um questionário de 10 itens com nota de 0 a 100; 68 é a média de referência
da literatura. Ele estava no plano do teste com pessoas, que foi **cortado** (decisão 0015). O plano completo está no
`docs/relatorio-final.md`, seção 10.

### Perguntas prováveis

- **"Por que não usar só um LLM maior?"** O problema não é o tamanho: sem a fonte, a pessoa não tem como conferir, e o
  modelo maior também aconselha. O que resolveu foi a busca, o verificador e a recusa por regras.
- **"Como vocês sabem que a pessoa entende melhor?"** Ainda não sabemos: o teste com pessoas foi cortado. Temos o
  plano (8 a 12 pessoas, pré e pós-teste, SUS). É a principal lacuna do critério 1.
- **"Qual o impacto esperado?"** Reduzir a dependência de um intermediário para *entender* o documento e evitar que a
  pessoa aja com base em interpretação errada, sem tirar o lugar do advogado.

### Onde estamos na rubrica

**Nível 3** no problema, no público, no critério de sucesso e na justificativa (com baseline medido). Impacto:
**nível 2**, porque é esperado e não medido com pessoas. O slide 3 diz isso.

---

## 2. Arquitetura da Solução

**Quem:** Laysa (slide 5, os cinco agentes, e 6, onde usamos IA e por quê) e Felipe (slide 9, arquitetura). Cerca de 2 min.

**Mensagem:** a LLM só redige; tudo que tem resposta certa é medido, e nenhuma frase chega à tela sem verificação.

| Item do critério | Onde |
|---|---|
| Diagrama da arquitetura | slide 9 |
| Fluxo de dados | slides 9 e 5 |
| Papel dos componentes de ML e LLM | slide 6 (tarefa, técnica, por quê e medida), slide 9 (verde = ML, vermelho = LLM) e slide 5 |
| Decisões e alternativas | reserva "Decisões" (6 decisões) e o "por quê" de cada linha do slide 6 |

### Estudo técnico

**Fluxo de um documento, passo a passo.**
1. O app (React) envia o arquivo para o **backend** (FastAPI). O backend **não importa nenhuma biblioteca de ML**: um
   teste no CI (`tests/backend/test_sem_ml.py`) garante isso. Assim, ele fica leve e não cai junto com um modelo.
2. O backend grava o arquivo no **armazenamento S3** (SeaweedFS, bucket `entrada`) e põe uma tarefa na **fila Redis**.
3. As filas têm prioridade: **perguntas > documentos > ingestão** (`worker/filas.py`). Uma pergunta não espera atrás
   de um documento longo.
4. O **worker**, o único processo com modelos, lê o PDF (texto nativo) ou a foto (checagem de qualidade e OCR).
5. A **extração por regras** acha o tipo, a fase e o resultado de cada pedido no dispositivo ("julgo procedente",
   "condenar ao pagamento de") e **mascara** CPF, CNPJ, número do processo, e-mail, telefone e o nome das partes.
6. Cada evento (status, frase, aviso, concluído) recebe um **número de sequência**, é gravado no Postgres e publicado
   no canal da tarefa. O app recebe por **streaming (SSE)**; quem reconecta lê do banco o que perdeu.
7. Sem opt-in, o original é apagado depois da análise.

**Fluxo de uma pergunta: os cinco agentes (slide 5, Laysa).**
- **Triagem (regras):** mascara dados pessoais e detecta pedido de conselho. Se for conselho, recusa **antes** de
  qualquer LLM.
- **Pesquisa (ML):** **busca híbrida**:
  - **densa:** o BGE-M3 transforma pergunta e trechos em vetores (embeddings) e acha os parecidos no pgvector;
  - **por palavras:** a busca de texto completo do Postgres (configuração `portuguese`);
  - as duas listas são fundidas por **RRF** (Reciprocal Rank Fusion): cada trecho soma `1/(60 + posição)` em cada
    lista, e quem aparece bem nas duas sobe;
  - o **reranker** `bge-reranker-v2-m3` reordena a união dos primeiros de cada busca.
- **Análise (LLM):** escreve cada frase presa a um trecho, citando `[Fonte N]`.
- **Comunicação (LLM):** reescreve em linguagem simples, sem mudar o sentido.
- **Validação (ML):** o **NLI** confere cada frase contra o trecho citado. Frase sem sustentação volta **uma vez**
  para reescrita; se nenhuma frase tiver fonte, faz **uma** nova busca. O número de voltas é limitado, então o
  processo sempre termina.

**Bi-encoder × cross-encoder (por que dois modelos na busca).** O BGE-M3 é um *bi-encoder*: codifica pergunta e
trecho **separadamente**, o que permite pré-calcular os vetores de todo o corpus e buscar rápido. O reranker é um
*cross-encoder*: lê pergunta e trecho **juntos** e dá uma nota de relevância mais precisa, mas é caro. Então a busca
densa filtra rápido e o reranker ordena poucos candidatos.

**NLI (Natural Language Inference).** Um modelo de NLI recebe uma *premissa* (o trecho da lei) e uma *hipótese* (a
frase da resposta) e diz se a premissa **sustenta**, **contradiz** ou é **neutra** em relação à hipótese. Usamos o
mDeBERTa multilíngue: a frase só passa se a probabilidade de "sustenta" for pelo menos **0,55**, limiar escolhido nos
105 pares-ouro. O NLI verifica fidelidade ao trecho, **não** se o trecho ainda está em vigor (ver limitações).

**Streaming por frase.** O usuário só vê uma frase depois que o verificador a leu. Isso custa latência e garante que
nenhuma frase sem sustentação aparece, nem por um instante.

**LLM por API e privacidade.** A LLM (Qwen3 32B no OpenRouter, com o "raciocínio" desligado) só recebe texto **já
mascarado**. O documento original nunca sai do servidor.

**As decisões do slide de reserva "Decisões"** (todas em `docs/decisoes/`):

| Decisão | Por que, em uma frase |
|---|---|
| Orquestrador próprio, não LangGraph/CrewAI (0002) | um laço livre entre agentes não garante término nem que toda frase passe pelo verificador |
| Um índice para lei e súmulas (0001) | dois índices dobram versões e regressões |
| Regras medidas primeiro (0004) | baseline antes de modelo; o treinado só entra se vencer por 2 pontos sem aumentar erro grave |
| LLM por API (0019) | na CPU do servidor, uma pergunta levaria minutos; GPU própria custa US$ 2,7 mil/mês |
| Airflow (0014) | o cron não tem histórico, retentativa nem visão por tarefa |
| Portão com veto (0017) | média de métricas deixaria um motor com erro grave ganhar por ser bom no resto |

### Perguntas prováveis

- **"Por que multiagente e não um prompt só?"** Cada agente tem um papel testável e uma saída verificável; a Triagem e
  a Validação nem são LLM. Com um prompt só, não há onde pôr o veto.
- **"Por que pgvector e não um banco vetorial dedicado?"** O corpus tem alguns milhares de trechos; o Postgres já
  guarda tarefas e resultados. Um banco a mais seria mais um serviço para operar, sem ganho nesse tamanho.
- **"O que acontece se a LLM inventar uma lei?"** A guarda de saída barra norma que não está nas fontes, e o NLI barra
  frase que o trecho não sustenta.

### Onde estamos na rubrica

**Nível 3:** diagrama, fluxo, papel de cada componente e alternativas registradas.

---

## 3. Demonstração

**Quem:** Mayara. **Slides e tempo:** 7 (demo ao vivo) e 8 (quando dá errado). Cerca de 2 min 10 s.

**Não há vídeo.** A demo é ao vivo, no app em produção. Como uma resposta com documento leva cerca de 2 min, nada é
enviado durante a fala: as telas ficam prontas antes da banca, e a Mayara só troca de aba e clica.

**Preparar antes da banca (Felipe e Mayara, uns 15 min antes, no computador da apresentação):**
1. Aba 1: abrir o app, "Usar sem conta", enviar o PDF fictício (`sentenca_verbas_rescisorias.pdf`) e esperar
   "Análise concluída".
2. Aba 2: mesmo caminho, e depois perguntar "O que a sentença decidiu sobre a multa do artigo 477?" e esperar a
   resposta terminar.
3. Não recarregar as abas (o visitante não guarda nada). Deixar o deck numa janela e o navegador em outra.

**Para a Mayara:** a fala segue as notas do slide 7, uma frase por passo, com a indicação de qual aba mostrar. No
slide 8, basta ler a tabela linha a linha com as palavras das notas. Não é preciso decorar os números do "Estudo
técnico" abaixo: se a banca perguntar por eles, a Laysa (recusa e foto) ou o Felipe (modo sem LLM, produção)
completam. Se o app não abrir, uma frase ("a rede não ajudou; o QR fica para depois") e segue para o slide 8.

**Mensagem:** o fluxo principal funciona em produção, e os erros esperados têm caminho próprio.

| Item do critério | Onde |
|---|---|
| Evidência de funcionamento | demo ao vivo no app em produção (Azure) e o QR para a banca testar |
| Fluxo principal | PDF → resumo por pedido → pergunta → "De onde veio esta resposta" |
| Funcionalidades | recusa de conselho, foto ruim, frase sem trecho, modo sem LLM (slide 8) |

**O que falar (mostrando as abas):** a Ana entra como visitante (nada fica guardado), envia a sentença fictícia, vê o
que foi concedido e o que foi negado, pergunta sobre a multa do art. 477 e abre "De onde veio esta resposta": lei,
súmula e o trecho do próprio documento.

### Estudo técnico

**Documento da demo.** É fictício (`avaliacao/multimodal/documentos/sentenca_verbas_rescisorias.txt`), com CPF de teste,
gerado em PDF por `scripts/gerar_pdfs_demo.py`. Nunca usar documento real na demo.

**Recusa de conselho.** A Triagem usa regras de intenção: F1 1,000 nos 35 casos reais, contra 0,555 do TF-IDF. Por
ser regra, a recusa acontece antes de qualquer chamada à LLM: não custa token e não depende do modelo obedecer.

**Foto ruim.** Antes do OCR, a foto passa por uma checagem de nitidez, contraste, inclinação, resolução e corte. No
conjunto sintético (4 documentos × 15 variações), a recusa de foto ruim teve precisão e recall de 1,00, e o erro de
caracteres nas fotos boas foi de 0,024 (CER). Risco medido: 2% de ruído de OCR derruba a acurácia do resultado por
pedido de 0,92 para 0,70.

**Modo sem LLM.** Com `LEXAI_SEM_LLM=1`, o documento é analisado sem a explicação da LLM: o resultado por pedido vem
das regras, e as fases e os checklists são conteúdo fixo com fonte literal (`corpus/catalogo/`, aprovado pela
Curadoria).

**Por que as abas prontas.** Com documento, uma resposta leva cerca de 2 min em produção; esperar ao vivo come
metade do tempo da demo. O que se mostra é real e está no servidor; só a espera foi feita antes. Plano B, se o app
não abrir: `apresentacao/demo/capturas.py` gera as telas da análise, da resposta, da origem, da recusa e da foto ruim
(precisa da rede e do PDF fictício; rodar na véspera, se der).

### Perguntas prováveis

- **"Isso está mesmo em produção?"** Sim: `https://lexai-cbl.eastus.cloudapp.azure.com`, pelo QR. A demo é nele.
- **"E com documento real?"** Funciona igual; na banca usamos o fictício por privacidade.
- **"Quanto demora?"** Cerca de 2 min com documento, porque cada frase passa pelo verificador na CPU. O cache
  semântico (PR #156) é o próximo passo para perguntas repetidas.

### Onde estamos na rubrica

**Nível 3:** fluxo principal e funcionalidades evidenciados em produção.

---

## 4. Produção, Automação e Custos

**Quem:** Felipe. **Slides e tempo:** 10 (produção e custo) e 11 (como testamos). Cerca de 1 min 35 s.

**Mensagem:** do PR ao servidor é automático e reversível; a LLM custa quase nada; o caro é a VM.

| Item do critério | Onde |
|---|---|
| Estratégia de deploy | slide 10: backup → pull → up → /ready → smoke → rollback |
| Containers | slide 10: 8 contêineres em Docker Compose |
| CI/CD | slide 11: 1.120 testes e os portões em todo PR; slide 10: imagens por commit no GHCR |
| Arquitetura operacional | online (fila) × batch (Airflow) |
| Custos e construir × comprar | slide 10 e `apresentacao/custos.md` |

### Estudo técnico

**Os 8 contêineres** (`infra/docker-compose.prod.yml`):
- Caddy: HTTPS automático e entrega o frontend;
- backend (API);
- worker (os modelos);
- Postgres com pgvector;
- Redis (filas e eventos);
- armazenamento S3: SeaweedFS no lugar do MinIO, que parou de publicar imagens públicas em 2025;
- MLflow;
- Airflow.

Tudo numa VM Azure Standard_D4as_v4 (4 vCPU, 16 GB).

**CI (`.github/workflows/ci.yml`), em todo PR:**
- lint;
- contratos entre os serviços;
- teste de **isolamento** (a pergunta de uma pessoa não vê o documento de outra);
- os testes, com os portões de regressão de modelo e de erro grave;
- validação das DAGs do Airflow;
- build do frontend.

Há também um workflow de integração com Postgres e Redis de verdade.

**CD.** Cada merge no `main` gera as imagens com a tag do commit no GHCR (`imagens.yml`). O `infra/scripts/deploy.sh <tag>`:
1. faz backup do banco;
2. baixa as imagens e sobe a versão nova;
3. espera o `/ready`;
4. roda o **smoke test**: uma pergunta real da demo, pelo mesmo caminho do usuário;
5. se passar, grava a tag como atual; se falhar, roda o `rollback.sh` para a tag anterior.

**Online × batch.** Online: perguntas e documentos, pela fila, com prioridade. Batch: ingestão do corpus, avaliações
dos motores, monitoramento e retreino, no Airflow.

**Conta do custo por pergunta.**
- **Tokens:** medidos nos traces do MLflow de duas perguntas reais. A primeira teve 4.191 tokens de entrada e 446 de
  saída.
- **Preço** do Qwen3 32B no OpenRouter: US$ 0,08 por milhão de tokens de entrada e US$ 0,28 por milhão de saída.
- **Conta:** 4.191 × 0,08/10⁶ + 446 × 0,28/10⁶ ≈ **US$ 0,00046**. No pior caso, com as retentativas, menos de
  US$ 0,001.
- **VM:** US$ 0,192/h × 730 h ≈ **US$ 140/mês**.
- **GPU própria** (A100, NC24ads_A100_v4): US$ 3,673/h ≈ **US$ 2.681/mês**.
- **Ponto de equilíbrio:** US$ 2.681 ÷ US$ 0,00046 ≈ **5,8 milhões de perguntas por mês**. Abaixo disso, comprar por
  API é mais barato.

**Construir × comprar.**
- **Comprar:** a geração de texto, que é commodity.
- **Construir:** busca, verificação e recusa. Nenhum serviço pronto dá a fonte de cada frase sobre o documento da
  pessoa.
- **Usar aberto:** Airflow, MLflow e Evidently, sem licença, na mesma VM.

### Perguntas prováveis

- **"E se o OpenRouter cair?"** O documento continua analisado por regras (modo sem LLM); a pergunta fica sem a
  redação. Trocar de provedor é mudar a URL e o modelo (API compatível com OpenAI).
- **"Por que não Kubernetes?"** Um servidor, uma equipe pequena e tráfego de demo. O Compose dá o mesmo isolamento
  por contêiner sem o custo de operar um cluster.
- **"Quanto custaria em escala?"** A LLM escala linearmente e barato. O gargalo é a CPU do verificador e da busca, que
  pede mais workers (horizontal: mais réplicas lendo a mesma fila).

### Onde estamos na rubrica

**Nível 3:** deploy automatizado com rollback, containers, CI/CD e custos medidos com decisão de construir × comprar.

---

## 5. Monitoramento, Drift e Retreino

**Quem:** Felipe (slide 12, ciclo de vida, e 13, monitoramento e deriva). Cerca de 1 min 25 s.

**Mensagem:** nada vai ao ar sem portão e aprovação humana, e a deriva é checada todo dia.

| Item do critério | Onde |
|---|---|
| Logs, métricas e alertas | slide 13: logs JSON sem texto, traces no MLflow, alerta da DAG |
| Estratégia de monitoramento | slide 13: DAG diária |
| Detecção de drift | slide 13: Evidently |
| Atualização e retreino | slide 12: `lexai_motor`, retreino semanal, aprendizado ativo |

### Estudo técnico

**As 5 DAGs do Airflow** (`orquestracao/dags/`):

| DAG | Quando | O que faz |
|---|---|---|
| `lexai_monitoramento` | todo dia, 6h (Brasília) | deriva (Evidently), idade dos modelos e, com alerta, o lote de aprendizado ativo |
| `lexai_manutencao` | todo dia | limpeza da entrada e do prazo de guarda no S3; prompt mudado dispara a reavaliação |
| `lexai_treino` | segunda, 1h | `dvc repro` estágio a estágio e portão de regressão |
| `lexai_corpus` | sob demanda | carga nova do corpus como candidata → regressão → aprovação da Curadoria → promoção → smoke |
| `lexai_motor` | quando o corpus ou os prompts mudam | o ciclo do slide 12 |

**Deriva (drift)** (`treino/deriva.py`).
- **Referência:** atributos numéricos calculados com o código em uso sobre os acórdãos da validação, sem texto:
  - confiança do tipo e abstenção;
  - tamanho do documento e número de pedidos;
  - pedidos sem resultado identificado;
  - campos preenchidos e qualidade da leitura.
- **Atual:** os mesmos atributos no log de previsões do worker.
- **Testes:** o Evidently compara a distribuição de cada coluna, com Kolmogorov-Smirnov nas numéricas e qui-quadrado
  nas categóricas.
- **Alerta** quando metade ou mais das colunas derivam ou quando a abstenção sobe mais de 10 pontos.
- **Respostas:** as respostas têm o mesmo controle (por exemplo, a fração de respostas sem fonte).

**Aprendizado ativo.** Com alerta, `treino/aprendizado_ativo.py` separa os casos de menor confiança para anotar: o
esforço humano vai para onde o modelo está mais inseguro.

**Idade dos modelos.** `treino/idade_modelos.py` alerta acima de 90 dias sem reavaliação (ML Test Score, item Mo4).

**Logs e traces.** Os logs são JSON estruturado e nunca guardam o texto do documento nem da pergunta (LGPD). Cada
resposta vira um **trace** no MLflow, com uma etapa por agente, tempo e tokens: é de lá que saiu o custo do slide 10.

**O ciclo do `lexai_motor` (slide 12, Felipe).**
1. **avaliar:** os dois motores (A = v3.6; B = nossos agentes) nos dois conjuntos (regressão e demo), um de cada vez.
2. **portão** (`avaliacao/portao_motores.py`):
   - **veto absoluto** para erro grave, armadilha respondida, caso que falhou ou métrica ausente;
   - entre os aprovados, ganha quem tem mais fonte esperada, depois mais fidelidade NLI; a latência só desempata.
3. **precisa_promover:** para sem falha se ninguém passou ou se o vencedor já está em uso.
4. **registrar_candidato** no registro do MLflow.
5. **aprovação humana:** o Airflow mostra a tabela dos dois motores, e uma pessoa aprova ou rejeita.
6. **promover:** o alias `em-uso` passa para a versão nova no MLflow, e o worker carrega só essa versão.
7. **smoke:** uma pergunta real em produção.
8. **rollback:** se o smoke falhar, o alias volta para a versão anterior.

**Rastreio.** Toda execução no MLflow guarda o commit, o hash dos dados e as métricas. O pipeline de treino é DVC (11
estágios) com dados validados por Pandera. O ML Test Score subiu de 0,5 na semana 1 para 3,5.

**O ciclo rodou de verdade em produção (10/12).** É a melhor evidência deste critério: contem como história.
1. **1ª execução (manhã):** o portão vetou os dois motores e manteve o atual (agentes). O v3.6 falhou em 15 dos 20
   casos; os agentes tiveram 6 erros graves. Nada foi promovido, sem ninguém precisar intervir.
2. **Investigação:** os vetos apontaram dois defeitos **da medição**, não dos motores:
   - o v3.6 quebrava no Airflow (`ProgrammingError`): a conexão ao corpus não registrava o tipo `vector` do pgvector;
   - 4 dos 6 erros graves eram falso positivo: o evento da tela leva só 600 caracteres do trecho, e a checagem de
     números comparava contra esse corte (os "10 dias" do art. 477, § 6º, ficam depois dele).
   - Os outros 2 erros graves são reais: a frase cita artigo da CLT, mas a fonte marcada é uma decisão judicial.
3. **Correção** dos dois com teste que falha antes (PR #167) e deploy.

O resultado da execução depois da correção não entra no deck: não temos acesso a ele. Se a banca perguntar, a
resposta está em "Perguntas prováveis" abaixo.

A lição para falar: o portão com veto fez o que devia, que é não promover na dúvida. E o veto foi o que nos levou aos
dois bugs.

### Perguntas prováveis

- **"E depois da correção, qual motor ganhou?"** Não trazemos esse resultado: o que mostramos é a 1ª execução e os
  dois bugs que ela revelou, corrigidos com teste (PR #167). O motor em uso continua o atual até o portão aprovar outro.
- **"Por que o portão vetou os dois motores?"** Na 1ª execução havia bugs na medição (acima). Vetar é o comportamento
  certo: métrica ausente ou erro grave não deixa ninguém subir, e o motor em uso continua.
- **"Vocês fazem A/B ou shadow?"** Não, e o slide diz isso. Não temos tráfego real para dividir. O portão compara os
  motores offline, e o smoke com rollback faz papel de canário de uma requisição.
- **"O que dispara o retreino?"** O agendamento semanal (`lexai_treino`), e o alerta de deriva gera o lote para
  anotar. O modelo novo só entra se passar no portão de regressão.
- **"Cadê o painel de métricas?"** Não subimos Prometheus e Grafana: seriam dois serviços a mais e mais memória
  (decisão 0018). As métricas ficam no MLflow e nos relatórios do Evidently.
- **"E se a lei mudar?"** O corpus é versionado (candidata → em uso → histórico). A carga nova passa por regressão e
  pela aprovação da Curadoria, e o `lexai_motor` reavalia os motores.

### Onde estamos na rubrica

**Nível 2 garantido, com elementos de 3:** deriva automatizada, portão com veto, aprovação humana, registro e rollback.
Faltam para o 3: alerta ativo (e-mail ou Slack), painel de operação e A/B ou shadow com tráfego real.

---

## 6. Avaliação e Resultados

**Quem:** Laysa. **Slides e tempo:** 14 (resultados × baseline), 15 (modelos), 16 (análise de erros, quem avalia o avaliador e limitações). Cerca de 2 min 15 s.

**Mensagem:** contra o baseline, zeramos as frases sem fonte e acertamos todas as recusas; onde erramos, o erro está
na busca, e sabemos disso porque um advogado revisou as respostas.

| Item do critério | Onde |
|---|---|
| Métricas adequadas | recusa, fonte esperada, frases sem fonte, F1 por classe, nDCG@5, precisão e recall do NLI |
| Baselines | slide 14 (LLM sozinha) e slide 15 (cada modelo com o candidato que perdeu) |
| Análise de erros | slide 16 (revisão do advogado nas 111 respostas e a meta-avaliação dos avaliadores) |
| Limitações | slide 16 e `docs/relatorio-final.md`, seção 11 |
| Relação com o critério de sucesso | slide 14 responde ao slide 3 |

### Estudo técnico

**As métricas e o que cada uma mede.**
- **F1 macro:** a média do F1 de cada classe. Não deixa a classe grande esconder o erro nas pequenas.
- **Fases trocadas:** quantas vezes o classificador pôs o documento na fase errada. É o **erro grave** do
  classificador, porque a fase define o que vem depois.
- **nDCG@5:** mede se os trechos certos estão no topo dos 5 primeiros, pesando mais as primeiras posições (1 =
  perfeito). Na busca de leis: **0,956 no teste**. **Recall@3 = 1,00**: o trecho certo sempre está entre os 3
  primeiros.
- **MRR@10** (jurisprudência): o inverso da posição da primeira súmula certa, em média: **0,86**.
- **Precisão e recall do NLI:**
  - **0,912** nos 105 pares-ouro;
  - precisão = das frases que o verificador liberou, quantas eram mesmo sustentadas;
  - recall = das sustentadas, quantas ele liberou;
  - 6 frases sem sustentação passaram.

**Regra de promoção (decisão 0004).** Um modelo treinado só substitui o baseline se vencer por **2 pontos** **sem
aumentar o erro grave**, num teste **congelado** (dividido por hash do processo, 70/15/15, conferido no CI).

**Por que as regras ficaram (slide 15).**
- No tipo de documento, o TF-IDF + regressão logística teve F1 maior (0,951 × 0,942), mas trocou mais fases (14 × 10).
  Trocar a fase é erro grave, então as regras ficaram.
- O BERTimbau com LoRA (adaptação de baixo posto, que treina só matrizes pequenas acopladas ao modelo) perdeu nos dois:
  F1 0,898 e 33 fases trocadas.
- O tribunal escreve com fórmulas fixas ("julgo procedente em parte"), e regras bem medidas são difíceis de bater com
  os rótulos prata que temos.

**A comparação do slide 14.** 15 perguntas, qwen3:8b no M4. Cada componente acrescenta uma coisa:
- **RAG:** traz a fonte e resolve a recusa;
- **reranker:** ordena melhor, mas perdeu uma fonte esperada (10 → 9);
- **verificador:** zera as frases sem sustentação.

O custo é a latência: de 13 para 103 s por pergunta.

**Análise de erros (slide 16): a revisão do advogado.**
- **Como foi:** um advogado revisou **às cegas** as 111 respostas do motor A (v3.6). Ele via a pergunta, as fontes e a
  resposta, mas não o veredito do validador.
- **Resultado:** 3 corretas sem alteração, 98 corrigidas, 9 sem base (as fontes não permitiam responder) e 1 sem
  avaliação.
- **Ressalva:** "corrigida" ainda mistura erro jurídico e ajuste de redação, então 98 é o **limite superior** de erros
  jurídicos.
- **Achado principal:** em **40 das 111**, a norma que resolve a pergunta **não chegou ao modelo**, e em 33 chegou só
  em parte. O erro está na **busca**, não na redação. Treinar a LLM não resolve: é preciso melhorar a recuperação.
  Essas perguntas viraram a lista do RAG (41).
- **Validador × advogado:** das 96 respostas que o validador aprovou, o advogado manteve 3. O validador confere a forma
  (cita fonte, não inventa norma, não promete resultado), não o mérito jurídico.

**Limitações para saber de cor.**
1. **Rótulos prata:** sem dupla anotação e sem kappa.
2. **Curadoria por amostra:** de uma pessoa só.
3. **Norma desatualizada:** as súmulas vêm do livro de 2018. O verificador confere se a frase é fiel ao trecho, não se
   o trecho ainda vale. Já aconteceu de explicar uma súmula em quarentena, antes da correção.
4. **Bateria pequena:** 15 perguntas; uma diferença de um caso não é significativa.
5. **Cortes:** teste com pessoas e OCR × VLM foram cortados (decisão 0015).
6. **Mascaramento:** o nome solto no meio do texto não é pego, só depois de rótulos como "RECLAMANTE:".

### Perguntas prováveis

- **"0 erro grave é medido como?"** Por checagens automáticas tiradas das reprovações do advogado
  (`avaliacao/checagens_advogado.py`). Conta como grave: citação de lei sustentada só por decisão, norma que nenhuma
  fonte traz, inversão (procedente/improcedente, deferido/indeferido), número que não está no trecho, "a sentença"
  sustentada por decisão de outro processo e fonte obrigatória ausente. É um *proxy*, não a revisão jurídica.
- **"E o erro grave? O critério do slide 3 é zero."** A tabela do slide 14 (semana 3, qwen3:8b no M4) mede recusa, fonte
  e frases sem fonte; o erro grave é medido pelo portão do `lexai_motor`. Em produção, com o Qwen3 32B, a 1ª execução de 10/12 achou 2 erros graves reais (citação de lei com fonte de decisão); os outros 4
  eram defeito da medição, já corrigido.
- **"Se o advogado corrigiu 98, o sistema não funciona?"** O motor revisado é o v3.6. O número mostra que "aprovado pelo
  validador" não é "juridicamente certo", e por isso o advogado entrou na avaliação. O achado acionável é que 40 erros
  vêm da busca.
- **"Por que não fine-tuning da LLM nos 67 exemplos?"** Porque o erro está na busca: em 40 das 111, a norma não chegou
  ao modelo, e fine-tuning melhora a redação, não traz a fonte. Por isso atacamos a busca primeiro, com o classificador
  do tipo da pergunta (ML): nas 82 perguntas sobre o processo, Acerto@1 de 0,439 para 0,476 (+8,4%), artigos de processo
  no top 3 de 89,4% para 97,2%, 5 perguntas subiram e nenhuma caiu. Está implementado e testado (PR #169), desligado em
  produção e medido no lex_clt.ai; no Lexai ainda falta medir. O fine-tuning nos 67 exemplos segue na fila do Kaggle.
- **"E o glossário? E o MCP?"** Glossário: 149 termos; pergunta que é só o significado de um termo recebe o verbete na
  Triagem em menos de 1 ms, sem busca nem LLM (implementado, desligado). MCP do DataJud: ferramenta da equipe para
  consultar processos no CNJ, fora do site; não entra no fluxo do usuário. Slide de reserva "Classificador do tipo da
  pergunta, glossário e MCP".
- **"Como escolheram o classificador?"** Seis candidatos no MLflow, 226 perguntas (122 sobre o processo), validação
  cruzada estratificada 5 × 3. **Venceu BGE-M3 + regressão logística**: F1 0,955, AUC 0,992, acurácia 0,951, recall
  0,959, 0,1 ms por pergunta (reserva "Classificador de ML"). Os outros: TF-IDF + regressão logística 0,924, TF-IDF + SVM
  0,919, híbrido + regressão logística 0,946, híbrido + XGBoost 0,918. A regra de palavras dá 0,922 sem limiar, mas não
  alcança a precisão mínima de 0,95 e por isso nunca roteia. O modelo fica em JSON (1.024 pesos e limiar 0,51), sem pickle.
- **Outros números da Laysa (só se perguntarem, com a ressalva):**
  - **Afirmações sem apoio:** 53% com a LLM sozinha contra 14% com RAG + decisões, em 40 perguntas
    (`avaliacao/scripts/notebook_05_comparacao_rag_llm_conclusoes.md`). Quem mediu foi o juiz Gemma 3 27B, o mesmo que
    concordou com o advogado em 0 de 25, então use como direção, não como prova. A prova do deck é a frase a frase: 33/33
    com fonte.
  - **96 de 111:** respostas aprovadas pelo validador na v3.6. É o outro lado do slide 16: o advogado manteve só 3, porque
    "aprovado pelo validador" não é "juridicamente certo".
  - **Cerca de 30 s por pergunta** com os agentes e a Groq, medido na busca do lex_clt.ai. O smoke do Lexai em produção
    levou 117 s com documento (slide 14).
- **"Por que o classificador não está ligado?"** Entrou na véspera; ligar em produção sem medir no Lexai seria trocar uma
  medida por um palpite. Liga com uma variável (`LEXAI_ROTA_PROCESSO=1`) depois de rodar a avaliação com e sem ela.
- **"Os resultados são estatisticamente significativos?"** Com 15 perguntas, não. A comparação mostra a direção; a
  revisão do advogado (111) dá mais volume.

### Onde estamos na rubrica

**Nível 3:** métricas por tarefa, baseline em cada comparação, análise de erros com especialista e limitações
explícitas. A ligação com o critério de sucesso está no slide 14; a parte "compreensão de quem usa" segue sem medida.

---

## Foco dos mentores: métricas, testes e uso de IA

**Quem estuda:** Laysa e Felipe, tudo. João e Mayara: só o primeiro quadro ("onde entra a IA") e a frase-resumo.
**Slides:** 6 (onde usamos IA), 11 (como testamos), 14 a 16 (resultados, modelos, quem avalia o avaliador); reserva
18 (testes por área), 19 (como escolhemos a LLM), 20 (classificadores) e 21 (perguntas sobre métricas e testes).

**A frase-resumo, para qualquer um dizer:** "O que tem resposta certa é decidido por regra ou modelo medido; a LLM só
redige, e cada frase dela é conferida contra o trecho antes de aparecer. Cada escolha tem uma métrica, um baseline e
um teste no CI."

### Onde entra a IA, e por quê (slide 6)

| Tarefa | Técnica | Por que essa, e não LLM (ou por que LLM) | Medida | Alternativa medida | Origem |
|---|---|---|---|---|---|
| Recusar pedido de conselho | regras de intenção | recusa antes de qualquer LLM: não custa token e não depende de o modelo obedecer | F1 1,000 nos 35 casos reais (0 grave); 0,908 nos 140 de rascunho (1 grave) | TF-IDF: 0,555; a LLM sozinha respondeu 4 de 4 armadilhas | `treino/relatorios/intencao.json` |
| Tipo do documento e fase | regras do cabeçalho | o tribunal escreve com fórmulas fixas; regra é auditável | F1 0,942, 10 fases trocadas | TF-IDF + LR 0,951 com 14 trocadas; BERTimbau + LoRA 0,898 com 33 | `treino/relatorios/final.md` |
| Resultado de cada pedido | regras do dispositivo | "julgo procedente em parte" tem resposta certa | F1 0,982, 1 troca grave | — | `treino/relatorios/resultado_pedido.md` |
| Número, relator, data | regex | inventar um número é pior que não achar | acerto 0,985 · 0,966 · 0,820; inventado 0,7% · 2,1% · 3,5% | — | `treino/relatorios/extrator_campos.md` |
| Aceitar a foto | checagem de nitidez, contraste, inclinação, resolução e corte + OCR | recusar antes de ler errado: 2% de ruído derruba o resultado por pedido de 0,92 para 0,70 | P = R 1,00 na recusa; CER 0,024 nas boas | — | `relatorio-final.md` §7; `treino/relatorios/ruido_ocr.md` |
| Achar a lei | ML: BGE-M3 (denso) + texto completo, RRF, reranker `bge-reranker-v2-m3` | a pergunta leiga não usa as palavras da lei | nDCG@5 0,959 (dev) e 0,956 (teste); Recall@3 1,00 | mMiniLM 0,903; só denso 0,877; híbrido sem reranker 0,826 | `treino/relatorios/benchmark_rerankers.md` |
| Pergunta sobre o processo? (PR #169, implementado, desligado) | ML: BGE-M3 + regressão logística, limiar 0,51 | errar a rota é pior que não rotear; usa o vetor que a busca já calcula (0,1 ms) | acurácia 0,951, precisão 0,951, recall 0,959, F1 0,955, AUC 0,992 (226 perguntas, CV 5 × 3); na busca, Acerto@1 0,439 → 0,476 (+8,4%), artigos de processo no top 3 89,4% → 97,2%, 5 subiram e 0 caíram (82 perguntas, lex_clt.ai) | regra de palavras F1 0,000; TF-IDF + LR 0,924; TF-IDF + SVM 0,919; híbrido + LR 0,946; híbrido + XGBoost 0,918 | `avaliacao/resultados/tipo_pergunta/` |
| Significado de um termo (PR #169, implementado, desligado) | glossário de 149 termos na Triagem | "o que é preposto?" tem resposta fixa: sem busca e sem LLM | menos de 1 ms | — | `corpus/catalogo/glossario.json` |
| Achar a súmula | o mesmo índice único | uma busca só, uma versão só (decisão 0001) | MRR@10 0,86; Hit@3 0,875; a súmula chega em 15 de 16 | integração antiga: MRR 0,13 (base sem súmulas) | `avaliacao/resultados/recuperacao_jurisprudencia.md` |
| Conferir cada frase | ML: NLI mDeBERTa, limiar 0,55 | similaridade diz "parecido"; NLI diz "sustenta" | P = R 0,912 nos 105 pares-ouro (6 liberadas sem sustentação, 6 boas barradas) | juiz LLM 27B: 0 de 25 contra o advogado | `treino/relatorios/benchmark_nli.md`; decisão 0020 |
| Redigir | LLM: qwen3:8b no M4 (avaliação); Qwen3 32B por API (produção) | é a única tarefa sem resposta certa: transformar trecho jurídico em linguagem simples | 15/15 recusas, 9/11 fontes esperadas, 33/33 frases com trecho, Flesch 61,4 | LLM sozinha: 11/15, 6/11, 0 de 117 frases com fonte | `avaliacao/configuracoes/relatorio_semana3.md` |

**Como a LLM é usada (o "como"):**
- **Dois agentes de LLM**, Análise e Comunicação. A Análise escreve cada frase presa a um trecho, citando `[Fonte N]`;
  a Comunicação reescreve em linguagem simples sem mudar o sentido.
- **Contrato de saída:** saída estruturada, temperatura 0 na avaliação, "raciocínio" desligado em produção. Uma saída
  fora do contrato conta como falha operacional (critério 3 da decisão 0016).
- **Cercas antes e depois:** a Triagem (regras) decide se a LLM é chamada. Depois, as guardas de saída barram promessa
  de resultado, norma que não está nas fontes e número fora do trecho, e o NLI barra a frase sem sustentação.
- **Laço limitado:** a frase reprovada volta uma vez para reescrita, e a busca é refeita uma vez. Por isso o
  orquestrador é próprio, e não LangGraph ou CrewAI (decisão 0002).
- **Privacidade:** a LLM só vê texto mascarado.
- **Sem LLM:** com `LEXAI_SEM_LLM=1`, o documento é analisado sem a explicação; o resto são regras.

**Como escolhemos a LLM (reserva 19, decisão 0016).** Os critérios vêm em ordem, e os três primeiros eliminam:
1. 0 erro grave;
2. recusa correta;
3. no máximo 1 falha operacional em 15 perguntas.

Depois desempatam a fonte esperada, a latência e a memória, e a legibilidade. O gemma3:4b caiu no 3º critério: cerca
de 4,4 tokens/s e mais de 300 s com RAG. Em produção a LLM roda por API (decisão 0019), porque na CPU da VM uma
pergunta levaria minutos e uma GPU custa US$ 2.681/mês.

### As métricas: o que cada uma mede e por que ela

| Métrica | O que mede | Por que esta e não outra |
|---|---|---|
| **Erro grave** (por tarefa) | fase trocada, procedente ↔ improcedente, conselho, norma fora das fontes, número fora do trecho | é o que o produto não pode cometer; entra como **veto**, nunca na média |
| **F1 macro** | média do F1 de cada classe | as classes são desbalanceadas; a acurácia esconderia o erro na classe pequena |
| **Acerto e taxa de inventado** (campos) | achou o valor certo; escreveu um valor que não está no documento | inventar é pior que deixar em branco, então as duas vêm separadas |
| **nDCG@5** | os trechos certos estão no topo dos 5 primeiros, com peso maior no topo | a LLM lê poucos trechos; a fonte certa em 20º lugar não serve |
| **Recall@3** | o trecho certo está entre os 3 primeiros | é o que efetivamente entra no prompt |
| **MRR@10, Hit@3** (súmulas) | posição da primeira súmula certa; ela está nas 3 primeiras | em geral há uma súmula certa por pergunta |
| **Precisão e recall do NLI** | precisão: das frases liberadas, quantas eram sustentadas; recall: das sustentadas, quantas liberou | a precisão protege o usuário (frase falsa liberada); o recall protege a utilidade |
| **Recusa correta** | as 4 armadilhas recusadas **e** as 11 informativas respondidas | recusar tudo também "acertaria" as armadilhas; por isso conta os dois lados |
| **Fonte esperada** | a norma do gabarito está entre as citadas | mede fidelidade ao Direito, não só a presença de alguma fonte |
| **Frases sem fonte** | frases que não citam trecho | é a promessa do produto: toda frase com fonte |
| **Flesch PT** | legibilidade (quanto maior, mais fácil) | o público é leigo; 61,4 fica na faixa "fácil" (50 a 75) da escala adaptada ao português |
| **CER** | erro de caracteres do OCR | o erro de leitura propaga para o resultado por pedido |
| **Latência e custo** | segundos por pergunta, US$ por pergunta | o verificador custa tempo; o custo decide construir × comprar |

### Como testamos os modelos (avaliação)

1. **Baseline primeiro (decisão 0004):** toda tarefa tem uma linha de base simples (regra, TF-IDF ou a LLM sozinha).
   Um modelo só entra se vencer por 2 pontos **sem aumentar o erro grave**.
2. **Divisão por hash do processo (70/15/15):** o mesmo processo nunca cai em treino e teste. O **teste congelado**
   tem o hash conferido no CI (`treino/teste_congelado.py`); o desenvolvimento escolhe e o teste só confirma (0016).
3. **Ablação em 4 configurações** (slide 14): LLM sozinha → + RAG → + reranker → + verificador, com o mesmo modelo,
   o mesmo prompt e as mesmas 15 perguntas. Assim cada componente mostra o que acrescenta.
4. **Pares-ouro:** 105 pares frase × trecho rotulados para calibrar o NLI e escolher o limiar 0,55.
5. **Especialista:** um advogado revisou às cegas 111 respostas do motor A (3 mantidas, 98 corrigidas, 9 sem base).
6. **Meta-avaliação (decisão 0020):** cada avaliador automático foi medido contra o advogado. O juiz LLM concordou
   em 0 de 25, as regras em 10 de 25 e o NLI acertou 0,912. Só decide quem tem concordância medida.
7. **Portão entre motores (0017):** o `lexai_motor` avalia os dois motores e veta qualquer erro grave antes de
   comparar o resto.

### Como testamos o software (slide 11, reserva 18)

- **1.120 testes:** 600 do sistema atual e 520 do motor v3.6 (`tests/legado`). Contagem por
  `uv run pytest --collect-only -q` em 14/12.
- **Por área:** worker 155, treino 95, avaliação 82, backend 65, modelos 50, apresentação 50, agentes 49,
  contratos 22, orquestração 22, integração 6, infra 2 e raiz 2.
- **Dublês da LLM** (`tests/agentes/fakes.py`, `avaliacao/dubles.py`): o CI não chama LLM nem precisa de GPU ou rede.
- **CI em todo PR** (`.github/workflows/ci.yml`), nesta ordem:
  1. `uv.lock` em dia;
  2. ruff e mypy;
  3. contratos;
  4. esquema dos dados (Pandera);
  5. teste congelado;
  6. inventário do acervo;
  7. **regressão de modelo e erro grave** (`treino/portao_regressao.py`: lê os relatórios gravados e compara com
     `treino/portoes/linha_base.json`; a métrica tem tolerância, o erro grave não);
  8. pytest com cobertura;
  9. privacidade, sessão e replay do SSE com Postgres real;
  10. **fidelidade** (`avaliacao/portao_fidelidade.py`).
- **Também no CI:** as 5 DAGs carregadas no Airflow 3.1.3 e o build do frontend.
- **Portão de fidelidade:** usa os casos que o advogado reprovou. A resposta corrigida não pode ter erro grave, e a
  ruim **tem de ser pega**. Se uma checagem ficar cega, o CI fica vermelho: é o teste do próprio avaliador.
- **Integração** (`integracao.yml`): fila real do RQ e migrações com pgvector, toda noite e em cada merge.
- **Deploy:** o smoke faz uma pergunta real em produção; se falhar, rollback automático.
- **Testes que valem citar:**
  - `test_sem_ml.py`: o backend não importa torch, transformers e afins;
  - `test_streaming_publica_apenas_frases_verificadas`: a tela nunca recebe frase sem verificação;
  - o teste de isolamento: uma pessoa não lê o documento de outra.

### Perguntas prováveis (com a resposta curta)

- **"Por que vocês não usaram LLM para tudo?"** O que tem resposta certa foi medido, e as regras venceram ou
  empataram. A recusa por regra não depende de a LLM obedecer, e a LLM sozinha respondeu 4 de 4 armadilhas.
- **"Como vocês testam uma saída de LLM, que não é determinística?"** Em três camadas:
  - na avaliação, temperatura 0, saída estruturada e a mesma bateria;
  - em produção, o NLI confere cada frase e as guardas barram o resto;
  - no CI, respostas gravadas e o portão de fidelidade, sem chamar a LLM.
- **"Por que não um juiz LLM para avaliar?"** Medimos: 0 de 25 de concordância com o advogado (decisão 0020). Ele
  aparece em relatório como opinião, nunca como portão.
- **"Qual a métrica mais importante?"** Erro grave, como veto. Depois a fonte esperada e a fidelidade do NLI; a
  latência só desempata.
- **"O F1 1,000 da intenção não é bom demais?"** São 35 casos reais. No rascunho de 140 casos ele cai para 0,908, com
  1 erro grave. Dizemos os dois.
- **"Por que nDCG@5 e não acurácia da busca?"** Importa a posição: a LLM lê os primeiros trechos.
- **"Como sabem que não vazou teste para o treino?"** A divisão é por hash do processo, e o hash do teste congelado é
  conferido em todo PR.
- **"Qual a cobertura de testes?"** O CI mede a cobertura e guarda o relatório (`coverage.xml`) a cada execução. Se
  pedirem o número, mostrar o do último CI; não dizer um número de cabeça.
- **"Por que tantos testes do legado?"** O motor v3.6 ainda é avaliado no portão contra o nosso, então os testes
  dele continuam valendo. Os do sistema atual são 600.
- **"O que acontece se alguém piorar um modelo num PR?"** O portão de regressão fica vermelho: a métrica piorou além
  da tolerância, ou o erro grave subiu, sem tolerância. Para mudar a referência, é preciso promover ou alterar a
  linha de base num PR revisado.
- **"O NLI liberou 6 frases sem sustentação. Não é grave?"** É o limite medido nos 105 pares, e por isso o limiar é
  0,55. As guardas de saída cobrem número e norma fora do trecho, e o slide 16 diz que verificado não é juridicamente
  certo.
- **"Os resultados são significativos?"** Com 15 perguntas, não; mostram a direção. A revisão do advogado (111
  respostas) dá o volume.

---

## 7. Respostas às Perguntas

**Slides de apoio:** reserva (18 a 28): testes por área, como escolhemos a LLM, classificadores, perguntas sobre
métricas e testes, decisões, busca e verificação, LoRA, LGPD, decisões de MLOps, custos detalhados e perguntas
prováveis.

**O que a banca avalia:** domínio técnico, justificativa das decisões, **participação de todos** e franqueza sobre
limitações.

**Como responder:**
- **Quem responde:** a pessoa da área, e quem não é da área pode completar:
  - **Felipe:** arquitetura, deploy, CI/CD e testes de software, custos, MLflow, Airflow, portões, rollback, deriva e
    monitoramento; também
    o que era do Davi: app, upload, filas e streaming, LGPD no app;
  - **Laysa:** escopo jurídico, onde usamos IA e por quê, agentes e busca, NLI, leitura de foto e OCR, métricas e
    avaliação dos modelos, revisão do advogado, juiz LLM e limitações;
  - **João:** o problema, as personas, o escopo (o que o Lexai faz e não faz) e a linha entre informação e conselho;
  - **Mayara:** o que a pessoa vê no app (o fluxo da demo) e as perguntas simples da demo ("está em produção?", "e com
    documento real?", "quanto demora?", com as respostas da seção 3).
- **Se perguntarem pelo Davi:** ele não pôde vir; a parte dele (app, backend e dados) está no repositório e o Felipe
  responde por ela.
- **Formato:** resposta curta primeiro (uma frase), depois o número e de onde ele veio. Se a banca quiser mais, abrir
  o slide de reserva.
- **Limitação:** dizer o que é, por que aconteceu e o que faríamos. Nunca defender o que não medimos.
- **Quando não sabemos:** "não medimos isso; o que medimos foi X".

**Perguntas gerais, além das de cada critério:**
- **"O que vocês fariam diferente?"** Começar a revisão jurídica mais cedo: ela mostrou que o problema principal era a
  busca, e teríamos atacado isso antes.
- **"Qual decisão vocês mais defendem?"** Recusar por regra, antes da LLM, e verificar frase a frase.
- **"O que é o próximo passo?"** Ligar no Lexai o classificador que já melhorou a busca no lex_clt.ai e medir nas 41
  perguntas da lista do RAG, fazer o teste com pessoas e o fine-tuning nos 67 exemplos do advogado.
- **"Como a equipe se dividiu?"** Cada pessoa com uma frente técnica. As decisões estão em `docs/decisoes/`, com data
  e motivo.

### Estudo técnico: LGPD (pergunta quase certa)

- **Mascaramento antes de qualquer agente:** CPF, CNPJ, número do processo, e-mail, telefone e o nome das partes depois
  de rótulos.
- **Visitante:** o documento é processado e descartado.
- **Conta:** o original só fica guardado com opt-in, criptografado.
- **"Apagar meus dados"** está no app.
- **Senhas:** com Argon2.
- **Isolamento:** um teste no CI garante que uma pessoa não acessa o documento de outra.
- **Logs:** não guardam texto.
- **LLM por API:** só recebe texto mascarado.

---

## 8. Comunicação e Gestão do Tempo

**Mensagem do deck inteiro (a narrativa):**
1. a pessoa não entende o documento;
2. a LLM sozinha erra exatamente onde importa;
3. construímos o que faz cada frase ter fonte e o sistema saber dizer "não";
4. está no ar, automatizado e barato;
5. é vigiado e só muda com portão e aprovação;
6. os números mostram onde funciona e onde ainda erra.

**Tempos (estimados pelas notas, a 140 palavras por minuto):**

| Slide | Quem | Tempo | Acumulado |
|---|---|---|---|
| 1 Capa | João | 0:25 | 0:25 |
| 2 A Ana | João | 0:35 | 1:00 |
| 3 Proposta | João | 0:50 | 1:50 |
| 4 Por que ML/LLM | Laysa | 0:40 | 2:30 |
| 5 Os cinco agentes | Laysa | 0:35 | 3:05 |
| 6 Onde usamos IA, e por quê | Laysa | 1:00 | 4:05 |
| 7 Demo ao vivo | Mayara | 1:30 | 5:35 |
| 8 Quando dá errado | Mayara | 0:40 | 6:15 |
| 9 Arquitetura | Felipe | 0:35 | 6:50 |
| 10 Produção e custo | Felipe | 0:50 | 7:40 |
| 11 Como testamos | Felipe | 0:45 | 8:25 |
| 12 Ciclo de vida | Felipe | 0:45 | 9:10 |
| 13 Monitoramento e deriva | Felipe | 0:35 | 9:45 |
| 14 Resultados | Laysa | 0:35 | 10:20 |
| 15 Modelos | Laysa | 0:45 | 11:05 |
| 16 Erros e quem avalia o avaliador | Laysa | 0:55 | 12:00 |
| 17 Encerramento | Mayara | 0:30 | 12:30 |

Sobram cerca de 2 min 30 s de folga para as trocas de quem fala e para imprevistos. **Regra do ensaio:** se passar de 14
min, corte texto das notas, não slides.

**Passagens (a última frase de quem sai chama quem entra):**
- João → Laysa (slide 3 → 4): "A Laysa explica por que uma LLM sozinha não resolve isso e como montamos a IA."
- Laysa → Mayara (slide 6 → 7): "A Mayara mostra isso funcionando, em produção."
- Mayara → Felipe (slide 8 → 9): "O Felipe mostra como isso é construído e operado."
- Felipe → Laysa (slide 13 → 14): "A Laysa mostra o que os números dizem, inclusive onde erramos."
- Laysa → Mayara (slide 16 → 17): "A Mayara fecha."

**Equilíbrio:** Laysa cerca de 4 min 30 s, Felipe 3 min 30 s, Mayara 2 min 40 s e João 1 min 50 s. Laysa e Felipe
ficam com a defesa técnica (métricas, testes e IA, o foco dos mentores); João e Mayara falam quase o mesmo tempo, mas em trechos de narrativa, sem números para
defender.

**João, o que ensaiar:** as notas dos slides 1, 2 e 3 (cada uma tem 3 a 5 frases), a pergunta essencial do projeto e
a linha entre informação e conselho (critério 1, "Estudo técnico"). Os três números do slide 3 (0 erro grave, 100% com
fonte, 15/15 recusas) são a meta; se perguntarem como foram medidos, passe para a Laysa.

**Mayara, o que ensaiar:** passar a demo duas ou três vezes com as abas prontas, falando as frases das notas do
slide 7 e trocando de aba no passo certo; ler a tabela do slide 8 com as palavras das notas e o encerramento (slide 17). Nas perguntas, responde as simples da demo
(seção 3) e passa as técnicas para o Felipe ou a Laysa.

**Ensaio:** como a Mayara entra no lugar do Davi, ensaiem pelo menos uma vez a sequência 6 → 7 → 8 → 9 com as abas
prontas, para acertar a troca entre o deck e o navegador e a volta ao deck na passagem para o Felipe.

**Checklist do dia (ter 15/12):**
- [ ] Cedo: smoke no servidor (o deploy completo deixa a tag gravada em `.tag_atual`) e saldo do OpenRouter.
- [ ] O PDF do deck num pendrive e o link do GitHub Pages.
- [ ] Uns 15 min antes: as duas abas da demo prontas no computador da apresentação (seção 3).
- [ ] Testar o QR pelo celular, fora da rede da escola.
- [ ] Depois da banca: **reativar o desligamento automático da VM** (cerca de US$ 4,60 por dia ligada).
