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
Siga direto para o próximo slide (ainda é você): "E onde exatamente entra a IA em cada passo."
Origem: docs/decisoes/0002-orquestracao-multiagente.md.
-->

---

<!-- _class: densa -->

# Onde usamos IA, e por quê

| Tarefa | Como | Por quê | Medida |
|---|---|---|---|
| Recusar pedido de conselho | regras | não depende de a LLM obedecer | F1 1,000 (35 casos reais) |
| Tipo, fase e resultado do pedido | regras | venceram os modelos treinados | F1 0,942 e 0,982 |
| Aceitar ou recusar a foto | checagem de imagem + OCR | recusar antes de ler errado | P = R 1,00 · CER 0,024 |
| Achar a lei e a súmula | ML: BGE-M3 + reranker | acha pelo sentido, não só pela palavra | nDCG@5 0,956 |
| Pergunta sobre o processo? * | ML: **BGE-M3 + regressão logística**, o melhor de 6 | põe os artigos de processo na frente | **F1 0,955** · Acerto@1 0,439 → 0,476 |
| Conferir cada frase | ML: NLI mDeBERTa | mede sustentação, não semelhança | P = R 0,912 |
| Redigir a explicação | LLM: Qwen3 | a única tarefa sem resposta certa | 33/33 frases com fonte |

<span class="nota">* implementado e testado (PR #169), desligado em produção; medido em 82 perguntas no lex_clt.ai</span>

<!--
[3:05–4:05 · Laysa] Critério 2 (papel de ML e LLM) e 6.
A regra do projeto: o que tem resposta certa é decidido por regra ou modelo medido; a LLM só redige. Cada linha tem a medida que justifica a escolha.
Conselho: regras, antes de qualquer LLM; não custa token e não depende de o modelo obedecer. Tipo, fase e resultado: regras, porque venceram os treinados sem aumentar o erro grave (slide 15).
Busca: o BGE-M3 transforma pergunta e trecho em vetores e acha pelo sentido; o reranker lê os dois juntos e reordena. Verificação: o NLI diz se o trecho sustenta a frase, não se é parecido.
Classificador do tipo da pergunta (ML): venceu 6 candidatos no MLflow, com F1 0,955 e AUC 0,992 (reserva "Classificador de ML"). Diz se a pergunta é sobre o processo e, com confiança, põe os artigos de processo da CLT e do CPC na frente. Atacamos a busca porque é nela que está o erro (slide 16). Em 82 perguntas no lex_clt.ai, o artigo certo em 1º lugar subiu de 36 para 39 e nenhuma pergunta piorou. Está implementado, desligado em produção, a medir no Lexai.
Glossário (149 termos): pergunta que é só o significado de um termo ("o que é preposto?") recebe o verbete na Triagem, em menos de 1 ms, sem busca e sem LLM. Também implementado e desligado.
A LLM entra só na redação, e só com texto mascarado. O preço é a latência: cada frase passa pelo verificador.
Passagem: "A Mayara mostra isso funcionando, em produção."
Origem: treino/relatorios/final.md; avaliacao/resultados/metricas_finais_ia.md (33/33 com qwen3:8b no M4; em produção, o Qwen3 32B por API); relatorio-final.md §7 (foto); PR #169, avaliacao/resultados/tipo_pergunta/ (classificador e busca).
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
[4:05–5:35 · Mayara] Critério 3. Demo ao vivo no app em produção (Azure). Sem vídeo.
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
[5:35–6:15 · Mayara] Critério 3.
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
[6:15–6:50 · Felipe] Critério 2.
O app fala com um backend que não carrega nenhuma biblioteca de ML (há um teste no CI que garante isso). O trabalho pesado vai por fila Redis para o worker, o único processo com modelos.
Verde é ML: leitura e OCR, regras de tipo e fase, busca BGE-M3 com reranker, verificador NLI. Vermelho é LLM: só a redação, por API, e só com texto já mascarado.
Postgres com pgvector guarda o corpus, as tarefas e os resultados. MLflow, Airflow e GitHub Actions operam o ciclo de vida.
Origem: relatorio-final.md, seção 3; infra/docker-compose.prod.yml.
-->

---

# Produção e custo: do PR ao servidor, US$ 0,0005 por pergunta

<div class="colunas">
<div>

- **8 contêineres** numa VM Azure
- **Imagens** no GHCR a cada merge
- **Deploy**: backup → up → /ready → smoke → rollback

</div>
<div>

| Item | Custo |
|---|---|
| LLM por pergunta (Qwen3 32B) | US$ 0,0005 |
| VM Azure (4 vCPU, 16 GB) | US$ 140/mês |
| GPU própria (A100) | US$ 2.681/mês |

</div>
</div>

<!--
[6:50–7:40 · Felipe] Critério 4.
Tudo roda em Docker Compose numa VM da Azure: Caddy, backend, worker, Postgres, Redis, armazenamento S3, MLflow e Airflow. Cada merge gera as imagens com a tag do commit; o deploy faz backup, sobe a versão nova, espera o /ready, faz uma pergunta real e volta à versão anterior se falhar.
Custo: medimos os tokens nos traces do MLflow (cerca de 4.200 de entrada e 400 de saída): menos de um décimo de centavo de dólar por pergunta. Uma GPU própria só compensaria acima de 5,8 milhões de perguntas por mês.
Compramos a geração de texto; construímos busca, verificação e recusa, que é o que dá a fonte de cada frase.
Origem: infra/scripts/deploy.sh; apresentacao/custos.md (preços de 10/12).
-->

---

# Como testamos: 1.120 testes e portões em todo PR

<div class="destaque">
<div><b>1.120</b><span>testes (600 do sistema, 520 do motor v3.6)</span></div>
<div><b>0</b><span>chamadas à LLM no CI: dublês e respostas gravadas</span></div>
</div>

| Portão no CI | Fica vermelho se... |
|---|---|
| Teste congelado | o conjunto de teste mudar |
| Regressão de modelo | a métrica piorar ou o erro grave subir |
| Fidelidade | uma checagem de erro grave ficar cega |
| Privacidade (Postgres) | alguém ler o documento de outro |
| Contratos e Pandera | agente ou dado mudar de formato |
| Backend sem ML | o backend importar biblioteca de ML |

<!--
[7:40–8:25 · Felipe] Testes de software e de modelo (critérios 4 e 6).
São três camadas. Unitários: 600 testes do sistema atual, com dublês da LLM, então o CI não depende de rede nem de GPU. Portões de ML: leem os relatórios gravados; a regressão compara cada modelo com a linha de base, e o erro grave não tem tolerância. Fidelidade: os casos que o advogado reprovou, com a resposta ruim e a corrigida; o CI fica vermelho se a checagem deixar de pegar a ruim, ou seja, testamos o próprio avaliador.
O teste congelado confere o hash do conjunto de teste: ele mede, nunca ajusta. Integração com Postgres e Redis de verdade roda toda noite e em cada merge.
Origem: .github/workflows/ci.yml e integracao.yml; treino/portao_regressao.py; avaliacao/portao_fidelidade.py; contagem por pytest --collect-only em 14/12.
-->

---

# Ciclo de vida: nada vai ao ar sem portão e aprovação

![w:1168](img/ciclo-mlops.svg)

<!--
[8:25–9:10 · Felipe] Critério 5.
O DAG lexai_motor avalia os dois motores de resposta nos dois conjuntos. O portão veta qualquer erro grave e depois compara fonte e NLI. Uma pessoa aprova vendo a tabela. Só então o alias "em-uso" muda no MLflow, e o smoke em produção confirma; se falhar, rollback.
Rodamos esse ciclo em produção em 10/12. Na primeira execução o portão vetou os dois motores e manteve o atual, sem ninguém intervir. Os vetos nos levaram a dois bugs da medição: o v3.6 quebrava no Airflow e a checagem de números lia o trecho cortado. Corrigimos os dois com um teste que falhava antes (PR #167).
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
[9:10–9:45 · Felipe] Critério 5.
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
[9:45–10:20 · Laysa] Critério 6.
Contra o baseline, o sistema completo zera as frases sem fonte e acerta todas as recusas. As métricas: recusa correta (as 4 armadilhas recusadas e as 11 informativas respondidas), fonte esperada (a norma do gabarito entre as citadas) e frases sem fonte. A legibilidade ficou em Flesch 61,4. O preço é latência: 103 s por pergunta no M4 com o qwen3:8b; em produção, com o Qwen3 32B por API, o smoke de uma pergunta levou 117 s em 10/12.
Ressalva honesta: são 15 perguntas; uma diferença de um caso não é significativa. O reranker perdeu uma fonte esperada (10 para 9); os critérios para mantê-lo estão na decisão 0016.
Origem: relatorio-final.md, seção 6 (avaliacao/configuracoes/relatorio_semana3.md).
-->

---

<!-- _class: densa -->

# Modelos: a métrica e o erro grave de cada um

| Tarefa | Em uso | Métrica | Erro grave | Candidato |
|---|---|---|---|---|
| Tipo e fase | regras | F1 0,942 | 10 fases trocadas | TF-IDF 0,951 (14) · LoRA 0,898 (33) |
| Resultado do pedido | regras | F1 0,982 | 1 troca | — |
| Pedido de conselho | regras | F1 1,000 | 0 | TF-IDF 0,555 |
| Campos (nº, relator, data) | regex | acerto 0,82 a 0,985 | inventado ≤ 3,5% | — |
| Busca de leis | BGE-M3 + reranker | nDCG@5 0,956 | — | sem reranker 0,826 |
| Súmulas | BGE-M3 + reranker | MRR@10 0,86 | — | — |
| Verificador | NLI mDeBERTa | P = R 0,912 | 6 liberadas | — |

<!--
[10:20–11:05 · Laysa] Critério 6.
Regra de promoção (decisão 0004): um modelo treinado só entra se vencer o baseline por 2 pontos sem aumentar o erro grave, num teste congelado (70/15/15 por hash do processo).
Leia a coluna de erro grave: no tipo, o TF-IDF teve F1 maior, mas trocou 14 fases contra 10; trocar a fase é erro grave, ficaram as regras. O BERTimbau com LoRA perdeu nos dois.
Pedido de conselho: 1,000 nos 35 casos reais; no rascunho de 140 casos, 0,908 com 1 erro grave.
Campos: acerto de 0,985 no número do processo, 0,966 no relator e 0,820 na data; inventado 0,7%, 2,1% e 3,5%.
Busca: nDCG@5 mede se os trechos certos estão no topo dos 5 primeiros; 0,956 no teste (Recall@3 1,00), e o reranker subiu de 0,826 (híbrido sem ele). Súmulas: MRR@10 0,86, Hit@3 0,875. NLI: 0,912 nos 105 pares-ouro.
Origem: treino/relatorios/final.md, intencao.json, benchmark_rerankers.md, benchmark_nli.md; avaliacao/resultados/metricas_finais_ia.md.
-->

---

# Onde erramos, e quem pode julgar a resposta

<div class="destaque">
<div><b>3 de 111</b><span>mantidas sem correção pelo advogado</span></div>
<div><b class="alerta">40</b><span>em que a fonte certa não chegou ao modelo</span></div>
</div>

| Avaliador | Concorda com o advogado? |
|---|---|
| Juiz LLM (27B) | 0 de 25 |
| Regras (checagens de erro grave) | 10 de 25 |
| NLI (frase × trecho) | 0,912 nos 105 pares-ouro |

<!--
[11:05–12:00 · Laysa] Critério 6 (análise de erros) e 8.
Um advogado revisou às cegas 111 respostas do motor A: manteve 3 sem alteração, corrigiu 98 e em 9 as fontes não permitiam responder. "Corrigida" mistura erro jurídico e redação; 98 é o limite superior.
O achado principal: em 40 das 111, a norma que resolve a pergunta não chegou ao modelo. O erro está na busca, não na redação; por isso o passo seguinte foi a busca, com o classificador de ML do slide 6, e não o fine-tuning da LLM.
E quem avalia o avaliador? Medimos cada um contra o advogado. Um juiz LLM aprovou 25 respostas que o advogado reprovou: concordância zero. Por isso nenhum LLM decide portão (decisão 0020). As regras pegam 10 de 25 e são reprodutíveis; o NLI acerta 0,912.
Limitações: o verificador confere se a frase é fiel ao trecho, não se o trecho ainda vale; rótulos prata; sem teste com pessoas.
Passagem: "A Mayara fecha."
Origem: relatorio-final.md, seções 6 e 11 (#143); docs/decisoes/0020-juiz-llm-nao-e-portao.md.
-->

---

<!-- _class: lead -->

# Uma IA útil aqui é a que mostra a fonte e sabe dizer "não"

**Próximo passo:** ligar no Lexai o classificador que já melhorou a busca e medir nas 41 perguntas

![w:150](img/qr.svg)

Obrigado. Perguntas?

<!--
[12:00–12:30 · Mayara] Critério 8.
O que aprendemos: o valor não veio de um modelo maior, veio de medir. A LLM sozinha falhava exatamente onde o trabalhador mais precisa; o que fez diferença foi a busca, o verificador e as regras que sabem recusar.
Próximos passos: ligar no Lexai o classificador que já melhorou a busca e medir nas 41 perguntas da lista do RAG, o teste com pessoas e o fine-tuning nos 67 exemplos corrigidos pelo advogado.
Obrigado; o app está no QR.
-->

---

<!-- _class: reserva -->

# Testes por área

| Área | Testes | O que garantem |
|---|---|---|
| worker | 155 | leitura e foto, filas, verificador, streaming só de frase verificada |
| treino | 95 | classificadores, métricas, deriva, portão de regressão |
| avaliação | 82 | métricas, checagens do advogado, portões de motores e fidelidade |
| backend | 65 | API, sessão, privacidade, SSE com Postgres, sem ML |
| modelos e agentes | 99 | registro e promoção no MLflow, agentes com dublê da LLM |
| contratos, DAGs, infra, integração, deck | 104 | formatos entre serviços, DAGs, compose, Postgres real, slides |
| motor v3.6 (legado) | 520 | busca, chunking e avaliação do motor A |

<!--
Total 1.120 (pytest --collect-only em 14/12); o "sistema atual" são 600, o resto é o motor v3.6, que segue no portão dos motores.
No CI de PR rodam os testes sem serviços externos, com cobertura; os de integração (fila real do RQ, migrações com pgvector) rodam toda noite e em cada merge (integracao.yml).
-->

---

<!-- _class: reserva vencedor -->

# Classificador de ML: BGE-M3 + regressão logística venceu os 6 candidatos

| Candidato | F1 | AUC | Tempo por pergunta |
|---|---|---|---|
| Regra de palavras (sem ML) | 0,922 † | 0,915 | 0,002 ms |
| TF-IDF + regressão logística | 0,924 | 0,971 | 0,10 ms |
| TF-IDF + SVM linear | 0,919 | 0,972 | 0,10 ms |
| **BGE-M3 + regressão logística (escolhido)** | **0,955** | **0,992** | **0,1 ms** |
| Híbrido + regressão logística | 0,946 | 0,990 | 0,12 ms |
| Híbrido + XGBoost | 0,918 | 0,986 | 0,16 ms |

226 perguntas (122 sobre o processo), validação cruzada 5 × 3, MLflow. Acurácia 0,951, recall 0,959. <span class="nota">† sem limiar: a regra não alcança precisão 0,95 e nunca roteia</span>

<!--
Por que esse venceu: maior F1 (0,955) e maior AUC (0,992) entre os 6, com recall 0,959 e precisão 0,951, acima da precisão mínima de 0,95 que exigimos, porque errar a rota é pior que não rotear.
Custa quase nada: usa o vetor BGE-M3 que a busca já calcula; no serviço, é um produto escalar com 1.024 pesos guardados em JSON, sem pickle e sem scikit-learn (0,1 ms).
F1 dos demais é na rota, com o limiar que dá precisão 0,95. A regra de palavras não tem probabilidade, então não tem limiar de confiança: o 0,922 é com corte fixo e, na rota, ela não roteia nenhuma pergunta.
Origem: avaliacao/resultados/tipo_pergunta/classificador.json; treino/classificador_tipo_pergunta.py; experimento lexai-tipo-pergunta no MLflow (PR #169).
-->

---

<!-- _class: reserva -->

# Classificador do tipo da pergunta, glossário e MCP (PR #169)

| Busca nas 82 perguntas sobre o processo | Sem a rota | Com a rota |
|---|---|---|
| Acerto@1 | 0,439 | 0,476 (+8,4%) |
| Acerto@3 | 0,646 | 0,671 |
| MRR · nDCG@3 | 0,544 · 0,565 | 0,565 · 0,591 |
| Artigos de processo no top 3 | 89,4% | 97,2% |
| Artigo certo em 1º · entre os 3 primeiros | 36 · 53 de 82 | 39 · 55 de 82 |

Classificador: BGE-M3 + regressão logística, acurácia 0,951, F1 0,955, AUC 0,992, 0,1 ms. Glossário: 149 termos, menos de 1 ms, sem busca nem LLM. MCP do DataJud: ferramenta da equipe, fora do site.

<!--
Tudo implementado e testado no PR #169 (Laysa), desligado em produção por variável de ambiente (LEXAI_ROTA_PROCESSO, LEXAI_GLOSSARIO_TRIAGEM, LEXAI_PEDIR_DOCUMENTO). A busca foi medida no lex_clt.ai em 13/12; no Lexai, o ganho ainda precisa ser medido com e sem a variável.
Classificador escolhido entre regra de palavras, TF-IDF + LR, TF-IDF + SVM, híbrido + LR e híbrido + XGBoost, em validação cruzada 5 × 3 com 226 perguntas (122 processuais), no MLflow. A medida principal é a precisão da rota (0,951): errar a rota é pior que não rotear; abaixo de 0,51 de probabilidade, nada muda.
5 perguntas subiram de posição e nenhuma caiu. Em 26 das 82 o artigo certo não chega aos candidatos: a rota reordena, não traz o que a busca não achou. Acerto@5 ficou igual (0,671).
Glossário: "o que é preposto?" recebe o verbete na Triagem; pergunta que vai além do termo segue o fluxo normal. Pedido do documento: "saiu a sentença, ganhei?" explica e pede a foto ou o PDF, em vez da recusa genérica.
MCP do DataJud: servidor MCP para a equipe consultar processos no CNJ; não roda no site e não entra no fluxo do usuário.
Origem: avaliacao/resultados/tipo_pergunta/classificador.json e busca.json; docs/contribuicoes/triagem-classificador-mcp.md (PR #169).
-->

---

<!-- _class: reserva -->

# Como escolhemos a LLM (decisão 0016)

| Ordem | Critério | Tipo |
|---|---|---|
| 1 | 0 erro grave na configuração completa | eliminatório |
| 2 | recusa correta (no máximo 1 erro em 15) | eliminatório |
| 3 | no máximo 1 falha operacional em 15 | eliminatório |
| 4 | fonte esperada citada | desempate |
| 5 | tempo por pergunta e memória | desempate |
| 6 | legibilidade (Flesch PT) | desempate |

<!--
qwen3:8b no M4: 0 erro grave, 15/15 recusas, 9/11 fontes esperadas, 102,6 s, Flesch 61,4. O gemma3:4b caiu no critério 3: cerca de 4,4 tokens/s com saída estruturada, estourou os 300 s com RAG.
Em produção, o Qwen3 32B por API (decisão 0019): na CPU da VM, uma pergunta levaria minutos.
Por que não média de métricas nem juiz LLM: a média esconde o erro grave, e o juiz não tem rótulo de referência (0/25, decisão 0020).
Origem: docs/decisoes/0016-criterios-reranker-e-llm.md; avaliacao/configuracoes/relatorio_semana3.md.
-->

---

<!-- _class: reserva -->

# Classificadores: regras × TF-IDF × BERTimbau + LoRA

![w:1000](img/modelos.svg)

<!--
Tipo de documento no teste congelado: regras F1 0,942 com 10 fases trocadas; TF-IDF + LR 0,951 com 14; BERTimbau + LoRA 0,898 com 33 (3 épocas, 256 tokens: 0,882 e 63).
Intenção nos 35 casos reais: regras 1,000, TF-IDF 0,555.
Origem: treino/relatorios/final.md, lora_tipo.md.
-->

---

<!-- _class: reserva -->

# Perguntas sobre métricas e testes

| Pergunta | Resposta curta |
|---|---|
| Por que F1 macro? | a classe pequena não some na média |
| Por que nDCG@5? | a fonte certa tem de estar no topo, não só aparecer |
| Como testam a LLM? | contra o advogado, com regras e NLI; juiz LLM não decide |
| Os números são significativos? | 15 perguntas, não; a revisão de 111 dá volume |
| E se o teste vazar para o treino? | hash congelado no CI; o teste só mede |

<!--
Detalhe de cada resposta no roteiro, seção "Métricas, testes e IA".
-->

---

<!-- _class: reserva -->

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
Cada linha tem um registro de decisão no repositório, com contexto e alternativa.
Destaque: o portão escolhe o motor por veto. Um motor com um erro grave perde, mesmo que seja melhor em todo o resto, porque erro grave é o que este produto não pode cometer.
E o juiz LLM ficou fora dos portões: com 25 casos todos reprovados, calibrá-lo seria ajustar ao gabarito (decisão 0020).
Origem: docs/decisoes/0001, 0002, 0004, 0014, 0017, 0019.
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
O fine-tuning da LLM não resolve os 40 casos em que a fonte não chegou: isso é busca, e por isso veio antes o classificador do tipo da pergunta (reserva "Classificador, glossário e MCP").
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
| Por que não fine-tuning direto? | o erro está na busca (40 de 111); atacamos a busca: classificador de ML, Acerto@1 +8% |
| E se a lei mudar? | corpus versionado; nova carga passa por regressão e Curadoria |
| Funciona com foto de celular? | sim; foto ruim é recusada com motivo |
| Quanto custa escalar? | LLM quase zero; o custo é a VM |
| Por que dois motores? | o portão escolhe o que vai ao ar |

<!--
Mais respostas: latência de ~2 min com documento em produção é aceitável para leitura de um documento, não para chat; cache semântico (PR #156) é o próximo passo.
Por que não A/B: sem tráfego real suficiente; o portão offline e o smoke com rollback fazem esse papel por ora.
-->
