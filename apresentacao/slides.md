---
marp: true
theme: lexai
paginate: true
html: true
size: 16:9
lang: pt-BR
title: Lexai — apresentação final
---

<!-- _class: lead -->
<!-- _paginate: false -->

# Lexai

## Seu processo trabalhista explicado, frase a frase, com a fonte

Felipe · Davi · Laysa · Mayara · João
Residência em IA · Desafio 2 · 15/12/2026

![w:150](img/qr.svg)

<!--
[0:00–0:25 · João]
Boa tarde. Somos o grupo do Lexai, do Desafio 2: direitos trabalhistas.
Em 15 minutos vamos mostrar o problema, o sistema no ar, como ele é operado e o que os números dizem, inclusive onde ele erra.
O QR abre o app em produção; quem quiser pode testar durante a apresentação.
-->

---

# A Ana recebeu uma sentença e não sabe se ganhou

> "ANTE O EXPOSTO, julgo PARCIALMENTE PROCEDENTES os pedidos (...) Julgo improcedente o pedido de indenização por dano moral."

| Persona | Situação |
|---|---|
| **Ana**, 42, comércio | pouco contato com o mundo jurídico |
| **Rafael**, 29, serviços | sem advogado acompanhando |
| **Mariana**, 35, advogada | quer explicar melhor aos clientes |

<!--
[0:25–1:00 · João] Critério 1 (problema).
A Ana recebeu este trecho. "Parcialmente procedente" quer dizer que ganhou uma parte; ela não sabe qual, nem o que vem depois.
A pergunta essencial: como a IA ajuda o trabalhador a entender o processo, a fase e os próximos passos, sem substituir a orientação jurídica.
Escopo: Justiça do Trabalho, TRT-10 como piloto. Fora: prever quem ganha, redigir peças, aconselhar sobre o caso.
O trecho é do documento fictício da demo (avaliacao/multimodal/documentos/sentenca_verbas_rescisorias.txt).
Siga direto para o próximo slide (ainda é você): "O que o Lexai propõe é isto."
Origem: docs/relatorio-final.md, seção 2.
-->

---

# Explicar sem aconselhar, e medir isso

<div class="destaque">
<div><b>0</b><span>erro grave (resultado invertido, conselho)</span></div>
<div><b>100%</b><span>das frases com a fonte</span></div>
<div><b>15/15</b><span>pedidos de conselho recusados</span></div>
</div>

| Pode (informação) | Não pode (conselho) |
|---|---|
| "Cabe recurso ordinário em 8 dias (art. 895 da CLT)." | "Vale a pena recorrer." |

<!--
[1:00–1:50 · João] Critério 1 (sucesso).
A proposta: o Lexai lê o documento (PDF ou foto) e explica em linguagem simples o que foi decidido, em que fase o processo está e o que costuma vir depois. Cada frase mostra de onde veio: a lei, a súmula ou o próprio documento.
A linha que não cruzamos está na tabela: informação vale para qualquer trabalhador na mesma situação; conselho depende do caso da pessoa. Conselho o Lexai recusa e encaminha a advogado, Defensoria ou sindicato.
Como medimos o sucesso: nenhum erro grave, toda frase com fonte e todos os pedidos de conselho recusados. Ainda falta um teste com pessoas para medir se elas entendem melhor; ele está planejado, não foi feito.
Passagem: "A Laysa explica por que uma LLM sozinha não resolve isso e como montamos a IA."
Origem: relatorio-final.md, seções 2 e 10; 15/15 vem da comparação da semana 3.
-->

---

# A LLM sozinha aconselha e não cita fonte

![w:1050](img/configuracoes.svg)

<!--
[1:50–2:30 · Laysa] Critério 1 (por que ML/LLM).
Este é o nosso baseline: a mesma LLM sem nada em volta. Ela respondeu 4 das perguntas que deviam ser recusadas (11/15) e nenhuma das 117 frases trouxe fonte.
Com a busca, o reranker e o verificador: 15/15 recusas e todas as frases com o trecho citado. O custo é tempo: de 13 para 103 s por pergunta no M4.
Onde NÃO usamos LLM: o que tem resposta certa (tipo de documento, fase, resultado de cada pedido, se a pergunta pede conselho) é decidido por regras e modelos medidos.
Origem: avaliacao/configuracoes/relatorio_semana3.md (qwen3:8b, 15 perguntas); números em apresentacao/graficos.py.
-->

---

# Uma pergunta, cinco agentes, nenhuma frase sem verificação

![w:1168](img/agentes.svg)

<!--
[2:30–3:05 · Laysa] Critério 2.
A Triagem mascara dados pessoais e recusa pedido de conselho antes de qualquer LLM. A Pesquisa busca lei, súmulas e o documento da pessoa.
A Análise escreve cada frase presa a um trecho; a Comunicação simplifica; a Validação confere cada frase com NLI.
Frase sem sustentação volta uma vez para reescrita; se nenhuma tiver fonte, nova busca uma vez. O streaming é por frase: o usuário nunca vê uma frase que o verificador não leu.
Passagem: "Agora a Mayara mostra isso funcionando, em produção."
Origem: docs/decisoes/0002-orquestracao-multiagente.md.
-->

---

# Demo: o Lexai no ar

<div class="colunas">
<div>

1. A Ana envia a sentença (PDF fictício)
2. Recebe o resumo, pedido a pedido
3. Pergunta sobre a multa do art. 477
4. Abre "De onde veio esta resposta"

</div>
<div>

![w:300](img/qr.svg)

</div>
</div>

<!--
[3:05–4:35 · Mayara] Critério 3. Demo ao vivo no app em produção (Azure). Sem vídeo.
Antes da banca, deixe duas abas prontas (roteiro, seção 3): na aba 1 o PDF fictício já analisado; na aba 2 a pergunta da multa do art. 477 já respondida.
Fala, uma frase por passo:
1. (aba 1) "Este é o Lexai no ar. A Ana entrou como visitante, então nada fica guardado, e enviou a sentença."
2. "O resumo mostra, pedido a pedido, o que foi concedido e o que foi negado, com o trecho da sentença."
3. (aba 2) "Ela perguntou sobre a multa do artigo 477. Cada frase da resposta tem a fonte. A resposta leva cerca de 2 minutos, porque cada frase passa pelo verificador; por isso já deixamos esta pronta."
4. (clique em "De onde veio esta resposta") "Aqui aparecem a lei, a súmula e o trecho do próprio documento."
5. "Quem quiser testar, o QR abre o app."
Se o app não abrir: "A rede não ajudou; o QR fica para depois." e siga para o próximo slide.
Documento fictício: avaliacao/multimodal/documentos/.
-->

---

# Quando dá errado, o Lexai diz por quê

| Situação | O que o Lexai faz |
|---|---|
| "Vale a pena eu recorrer?" | recusa e encaminha, sem chamar a LLM |
| Foto desfocada ou cortada | recusa com o motivo e pede outra foto |
| Frase sem trecho que a sustente | não aparece na tela |
| LLM fora do ar | resultado por pedido, fases e checklists seguem (regras) |

<!--
[4:35–5:15 · Mayara] Critério 3.
E quando algo dá errado? Cada caso tem um caminho próprio; é só ler a tabela, linha a linha.
Se a pessoa pede conselho, como "vale a pena recorrer?", o Lexai recusa e indica onde buscar orientação, sem nem chamar a LLM.
Se a foto está desfocada ou cortada, ele diz o motivo e pede outra.
Frase que não tem um trecho que a sustente não aparece na tela.
E se a LLM sair do ar, o resultado de cada pedido, as fases e os checklists continuam funcionando, porque vêm de regras.
Passagem: "O Felipe mostra como isso é construído e operado."
Se perguntarem os números (F1 1,000 da recusa nos 35 casos reais; precisão e recall de 1,00 na foto ruim; LEXAI_SEM_LLM=1), passe para a Laysa ou o Felipe.
Origem: relatorio-final.md, seções 5, 7 e 9.
-->

---

# Arquitetura: a LLM só redige; o resto é medido

![w:1168](img/arquitetura.svg)

<!--
[5:15–5:55 · Felipe] Critério 2.
O app fala com um backend que não carrega nenhuma biblioteca de ML (há um teste no CI que garante isso). O trabalho pesado vai por fila Redis para o worker, o único processo com modelos.
Verde é ML: leitura e OCR, regras de tipo e fase, busca BGE-M3 com reranker, verificador NLI. Vermelho é LLM: só a redação, por API, e só com texto já mascarado.
Postgres com pgvector guarda o corpus, as tarefas e os resultados. MLflow, Airflow e GitHub Actions operam o ciclo de vida.
Origem: relatorio-final.md, seção 3; infra/docker-compose.prod.yml.
-->

---

# Decisões: o que escolhemos e o que deixamos

| Escolha | Alternativa descartada | Por quê |
|---|---|---|
| Orquestrador próprio | LangGraph, CrewAI | garantir término e verificador no fim |
| Um índice (lei + súmulas) | dois índices | metade das versões e regressões |
| Regras medidas primeiro | BERTimbau em tudo | regras empataram ou venceram |
| LLM por API | LLM na CPU do servidor | minutos por pergunta |
| Airflow | cron, Actions | histórico e retentativa por tarefa |
| Portão com veto por erro grave | média das métricas | erro grave não se compensa |

<!--
[5:55–6:25 · Felipe] Critério 2.
Cada linha tem um registro de decisão no repositório, com contexto e alternativa.
Destaque: o portão escolhe o motor por veto. Um motor com um erro grave perde, mesmo que seja melhor em todo o resto, porque erro grave é o que este produto não pode cometer.
E o juiz LLM ficou fora dos portões: com 25 casos todos reprovados, calibrá-lo seria ajustar ao gabarito (decisão 0020).
Origem: docs/decisoes/0001, 0002, 0004, 0014, 0017, 0019.
-->

---

# Produção: do PR ao servidor com smoke e rollback

<div class="colunas">
<div>

- **8 contêineres** numa VM Azure
- **CI** em todo PR: lint, contratos, isolamento, testes, DAGs, frontend
- **Imagens** no GHCR por commit
- **Deploy**: backup → pull → up → /ready → smoke → rollback

</div>
<div>

![w:600](img/cap-ci.png)

</div>
</div>

<!--
[6:25–7:00 · Felipe] Critério 4.
Tudo roda em Docker Compose numa VM da Azure: Caddy (HTTPS e o frontend), backend, worker, Postgres, Redis, armazenamento S3, MLflow e Airflow.
Cada PR passa pela CI; cada merge gera as imagens com a tag do commit. O deploy faz backup, sobe a versão nova, espera o /ready, faz uma pergunta real (smoke) e volta à versão anterior se falhar.
Online: perguntas e documentos pela fila, com prioridade para perguntas. Batch: ingestão do corpus e avaliações, no Airflow.
Origem: infra/scripts/deploy.sh; .github/workflows/.
-->

---

# Custo: US$ 0,0005 por pergunta; o caro é a VM

| Item | Custo |
|---|---|
| LLM por pergunta (Qwen3 32B, tokens medidos) | US$ 0,0005 |
| VM Azure D4as_v4 (4 vCPU, 16 GB) | US$ 140/mês |
| GPU própria para o LLM (A100) | US$ 2.681/mês |

**Compramos** a geração de texto. **Construímos** busca, verificação e recusa: o que dá a fonte de cada frase.

<!--
[7:00–7:45 · Felipe] Critério 4.
Medimos os tokens reais das perguntas em produção nos traces do MLflow: cerca de 4.200 de entrada e 400 de saída. Ao preço do OpenRouter, menos de um décimo de centavo de dólar.
Hospedar o LLM numa GPU só compensaria acima de uns 5,8 milhões de perguntas por mês. Um modelo comprado maior (Claude Sonnet) custaria cerca de 28 vezes mais por pergunta e não muda o que o verificador exige.
O que nenhum serviço pronto entrega é a fonte de cada frase sobre o documento da pessoa; isso nós construímos, com modelos abertos na CPU.
Origem: apresentacao/custos.md (preços de 10/12, API da Azure e do OpenRouter).
-->

---

# Ciclo de vida: nada vai ao ar sem portão e aprovação

![w:1168](img/ciclo-mlops.svg)

<!--
[7:45–8:30 · Felipe] Critério 5.
O DAG lexai_motor avalia os dois motores de resposta nos dois conjuntos. O portão veta qualquer erro grave e depois compara fonte e NLI. Uma pessoa aprova vendo a tabela. Só então o alias "em-uso" muda no MLflow, e o smoke em produção confirma; se falhar, rollback.
Rodamos esse ciclo em produção em 10/12. Na primeira execução o portão vetou os dois motores e manteve o atual, sem ninguém intervir. Os vetos nos levaram a dois bugs da medição: o v3.6 quebrava no Airflow e a checagem de números lia o trecho cortado. Corrigimos com teste e rodamos de novo. [RESULTADO DA 2ª EXECUÇÃO]
Com franqueza: não temos teste A/B nem shadow com tráfego real. O nosso "canário" é o smoke de uma pergunta real com rollback automático. Isso é nível 2 com elementos de 3.
Siga direto para o próximo slide (ainda é você): "E como sabemos quando o modelo piora?"
Origem: orquestracao/dags/lexai_motor.py; docs/decisoes/0017.
-->

---

# Monitoramento: deriva, logs sem dados pessoais e MLflow

- **Diário**: deriva (Evidently) e idade dos modelos
- **Cada resposta**: trace no MLflow, com tokens e latência
- **Logs JSON** sem texto da pessoa
- **Alerta** gera lote para anotar

<!--
[8:30–9:10 · Felipe] Critério 5.
O DAG lexai_monitoramento roda todo dia: compara as perguntas recentes com a referência (Evidently) e confere a idade dos modelos e do corpus.
Cada resposta vira um trace no MLflow com o tempo de cada agente e os tokens; é de lá que veio o custo por pergunta do slide de custos.
Os logs são JSON e nunca guardam o texto do documento ou da pergunta (LGPD).
Lacuna para o nível 3: não temos painel de operação nem alerta por e-mail; escolhemos não subir Prometheus e Grafana (decisão 0018).
Passagem: "A Laysa mostra o que os números dizem, inclusive onde erramos."
Origem: orquestracao/dags/lexai_monitoramento.py; docs/decisoes/0018-mlflow-como-centro.md.
-->

---

# Resultado: toda frase com fonte e todas as recusas certas

| Configuração | Recusa | Fonte esperada | Frases sem fonte | s/pergunta |
|---|---|---|---|---|
| LLM sozinha (baseline) | 11/15 | 6/11 | 117 de 117 | 13 |
| + RAG | 15/15 | 10/11 | 0 de 34 | 53 |
| + RAG + reranker | 15/15 | 9/11 | 0 de 45 | 71 |
| **Sistema completo** | **15/15** | **9/11** | **0 de 33** | **103** |

<!--
[9:10–9:45 · Laysa] Critério 6.
Contra o baseline, o sistema completo zera as frases sem fonte e acerta todas as recusas. O preço é latência: 103 s por pergunta no M4 com o qwen3:8b; em produção, com o Qwen3 32B por API, o smoke de uma pergunta levou 117 s em 10/12.
Ressalva honesta: são 15 perguntas; uma diferença de um caso não é significativa. O reranker perdeu uma fonte esperada (10 para 9); os critérios para mantê-lo estão na decisão 0016.
Origem: relatorio-final.md, seção 6 (avaliacao/configuracoes/relatorio_semana3.md).
-->

---

# Modelos: as regras venceram os treinados

![w:1000](img/modelos.svg)

<div class="destaque">
<div><b>0,956</b><span>nDCG@5 da busca de leis (teste)</span></div>
<div><b>0,912</b><span>precisão e recall do verificador NLI</span></div>
</div>

<!--
[9:45–10:30 · Laysa] Critério 6.
Regra de promoção: um modelo treinado só entra se vencer o baseline por 2 pontos sem aumentar o erro grave.
No tipo de documento, o TF-IDF teve F1 maior (0,951) mas trocou mais fases (14 contra 10), e trocar a fase é erro grave. O BERTimbau com LoRA ficou atrás nos dois (0,898; 33 fases trocadas). Ficaram as regras.
Na intenção, as regras acertaram os 35 casos reais (F1 1,000) contra 0,555 do TF-IDF.
Busca: nDCG@5 de 0,956 no teste. Verificador NLI mDeBERTa: 0,912 nos 105 pares-ouro.
Origem: treino/relatorios/final.md, benchmark_rerankers.md, benchmark_nli.md.
-->

---

# Onde erramos: a busca não trouxe a fonte certa

<div class="destaque">
<div><b>3 de 111</b><span>mantidas sem correção pelo advogado</span></div>
<div><b class="alerta">40</b><span>em que a fonte certa não chegou ao modelo</span></div>
</div>

- Verificado **não** é juridicamente certo
- Sem teste com pessoas; rótulos prata

<!--
[10:30–11:20 · Laysa] Critério 6 (análise de erros) e 8.
Um advogado revisou às cegas 111 respostas do motor A: manteve 3 sem alteração, corrigiu 98 e em 9 as fontes não permitiam responder. "Corrigida" ainda mistura erro jurídico e ajuste de redação; 98 é o limite superior.
O achado principal: em 40 das 111, a norma que resolve a pergunta não chegou ao modelo. O erro está na busca, não na redação; treinar a LLM não resolve isso. As 41 perguntas viraram a lista para melhorar a busca.
Limitações: o verificador confere se a frase é fiel ao trecho, não se o trecho ainda vale; rótulos prata sem dupla anotação; teste com pessoas e comparação OCR × VLM cortados (decisão 0015).
Passagem: "A Mayara fecha."
Origem: relatorio-final.md, seções 6 e 11 (#143).
-->

---

<!-- _class: lead -->

# Uma IA útil aqui é a que mostra a fonte e sabe dizer "não"

**Próximo passo:** melhorar a busca nas 41 perguntas em que a fonte não chegou

![w:150](img/qr.svg)

Obrigado. Perguntas?

<!--
[11:20–11:50 · Mayara] Critério 8.
O que aprendemos: o valor não veio de um modelo maior, veio de medir. A LLM sozinha falhava exatamente onde o trabalhador mais precisa; o que fez diferença foi a busca, o verificador e as regras que sabem recusar.
Próximos passos: melhorar a busca nas 41 perguntas da lista do RAG, o teste com pessoas e o fine-tuning nos 67 exemplos corrigidos pelo advogado.
Obrigado; o app está no QR.
-->

---

<!-- _class: reserva -->

# Busca e verificação

| Componente | Escolha | Número |
|---|---|---|
| Busca de leis | BGE-M3 + texto completo (RRF) + bge-reranker-v2-m3 | nDCG@5 0,956 · Recall@3 1,00 |
| Jurisprudência | 302 súmulas do TST, 203 acórdãos do TRT-10 | súmula esperada chega em 15 de 16 |
| Verificador | NLI mDeBERTa, limiar 0,55 | 0,912 nos 105 pares-ouro; 6 frases liberadas sem sustentação |

<!--
Se perguntarem por que não só a similaridade: o reranker lê pergunta e trecho juntos; o NLI decide se o trecho sustenta a frase, não se é parecido.
Três perguntas do gabarito esperam súmulas em quarentena (437, 90, 366) que a Reforma de 2017 alterou; nelas a resposta certa hoje é a CLT.
Origem: relatorio-final.md, seção 6.
-->

---

<!-- _class: reserva -->

# LoRA e fine-tuning

| Experimento | Resultado | Decisão |
|---|---|---|
| BERTimbau + LoRA, tipo (1 época, 512 tokens) | F1 0,898, 33 fases trocadas | não promovido |
| BERTimbau + LoRA (3 épocas, 256 tokens) | F1 0,882, 63 fases trocadas | não promovido |
| LoRA do Qwen3 8B, 67 exemplos do advogado | na fila do Kaggle | fora desta versão |

<!--
Por que não promovemos: a regra é vencer por 2 pontos sem aumentar erro grave, e os dois LoRA trocaram mais fases que as regras.
O fine-tuning da LLM não resolve os 40 casos em que a fonte não chegou: isso é busca.
Origem: relatorio-final.md, seções 5 e 12; treino/relatorios/lora_tipo.md.
-->

---

<!-- _class: reserva -->

# LGPD e privacidade

- CPF, CNPJ, processo, e-mail, telefone e nome das partes **mascarados**
- Visitante: documento processado e **descartado**
- Conta: original guardado só com **opt-in**, criptografado
- Teste de **isolamento** no CI: ninguém vê o documento de outro
- Logs sem texto; "apagar meus dados" no app

<!--
A LLM por API só recebe texto já mascarado. Limitação: nome solto no meio do texto (fora de "RECLAMANTE:" etc.) não é pego (worker/leitura/extracao.py).
Senhas com Argon2; consentimento gravado com a versão dos termos.
Origem: relatorio-final.md, seção 9.
-->

---

<!-- _class: reserva -->

# Decisões de MLOps

| Peça | Papel |
|---|---|
| DVC (11 estágios) + Pandera | pipeline reproduzível e dados validados |
| MLflow | rastreio com commit e hash; registro candidato → em uso |
| Airflow (5 DAGs) | corpus, motor, monitoramento, manutenção, treino |
| CI | portões de regressão e de erro grave em todo PR |
| Evidently | deriva diária e lote para aprendizado ativo |

<!--
ML Test Score saiu de 0,5 na semana 1 para 3,5.
Por que MLflow no centro e não Prometheus/Grafana: dois serviços a mais e mais memória para o ganho de um painel (decisão 0018).
Origem: relatorio-final.md, seção 8; docs/relatorio_mlops.md.
-->

---

<!-- _class: reserva -->

# Custos detalhados

| Item | Preço | Por mês |
|---|---|---|
| VM Azure D4as_v4, eastus | US$ 0,192/h | US$ 140 |
| A mesma VM, Spot | US$ 0,040/h | US$ 30 |
| AWS t4g.xlarge (plano B) | ~US$ 0,13/h | ~US$ 95 |
| GPU A100 (NC24ads_A100_v4) | US$ 3,673/h | US$ 2.681 |
| Qwen3 32B (OpenRouter) | US$ 0,08 / 0,28 por milhão de tokens | < US$ 1 por mil perguntas |

<!--
Tokens medidos em dois traces de produção: 4.191/446 e 4.141/320 (entrada/saída).
Preços de tabela de 10/12, sem impostos e sem créditos. Disco e rede não somados.
Origem: apresentacao/custos.md.
-->

---

<!-- _class: reserva -->

# Perguntas prováveis

| Pergunta | Resposta curta |
|---|---|
| Por que não fine-tuning direto? | o erro está na busca (40 de 111) |
| E se a lei mudar? | corpus versionado; nova carga passa por regressão e Curadoria |
| Funciona com foto de celular? | sim; foto ruim é recusada com motivo |
| Quanto custa escalar? | LLM quase zero; o custo é a VM |
| Por que dois motores? | o portão escolhe o que vai ao ar |

<!--
Mais respostas: latência de ~2 min com documento em produção é aceitável para leitura de um documento, não para chat; cache semântico (PR #156) é o próximo passo.
Por que não A/B: sem tráfego real suficiente; o portão offline e o smoke com rollback fazem esse papel por ora.
-->
