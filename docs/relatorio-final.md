# Relatório final — Lexai

Residência em IA · Desafio 2 (direitos trabalhistas) · Entrega final em 11/12/2026
Equipe: Felipe (ML, IA, MLOps e portões), Davi (software e dados), Laysa (Cientista de dados e Curadoria jurídica). Mayara e João estão ausentes (decisão 0015).

> **Estado deste documento (03/12):** rascunho v0, escrito por Felipe. As seções 4, 9 e 12 têm partes marcadas **[Davi]** e **[Laysa]** para o dono escrever. Os números citados vêm dos relatórios no repositório, com o caminho ao lado; os que mudarem na rodada final de 08/12 são atualizados pelo `python -m avaliacao.metricas_finais_ia`. A Laysa faz a revisão jurídica até 10/12 (#48).

## 1. Resumo

O Lexai lê o documento que o trabalhador recebeu (PDF do PJe ou foto do papel) e explica, em linguagem simples, o que ele decidiu, em que fase o processo está e o que costuma vir depois. **Cada frase mostra o trecho do documento, da lei ou da súmula que a sustenta**, e o sistema não diz o que a pessoa deve fazer.

**Resultado principal.** Na comparação das quatro configurações com o qwen3:8b (15 perguntas, `avaliacao/configuracoes/relatorio_semana3.md`):
- **LLM sozinha:** respondeu as 4 perguntas que deviam ser recusadas, e nenhuma das 117 frases teve fonte.
- **Sistema completo** (RAG + reranker + verificador): 15 de 15 recusas corretas, 0 erros graves no proxy automático e 33 de 33 frases com o trecho citado, ao custo de cerca de 100 s por pergunta no MacBook M4.

O que tem resposta certa (tipo de documento, fase, resultado de cada pedido, intenção da pergunta) é decidido por regras medidas, não pela LLM. Em todas as comparações, as regras venceram ou empataram com os modelos treinados.

## 2. Problema, pessoas e escopo

**Pergunta essencial:** como a IA pode ajudar trabalhadores a compreender seus processos trabalhistas, identificar a fase atual, entender os fundamentos das decisões e conhecer os possíveis próximos passos, de forma acessível, confiável e sem substituir a orientação jurídica profissional?

**Personas:**
- **Ana**, 42 anos, comércio, pouco contato com o mundo jurídico;
- **Rafael**, 29 anos, serviços, sem advogado acompanhando;
- **Mariana**, 35 anos, advogada trabalhista que quer explicar melhor aos clientes.

**Escopo:** Justiça do Trabalho, com o TRT-10 como piloto.
- **Dentro:** explicação do documento enviado, fase, próximos passos possíveis, provas que costumam aparecer, perguntas sobre o documento e sobre a lei.
- **Fora:** consulta automática ao PJe, previsão de quem ganha, redação de peças e aconselhamento sobre o caso. Explicar é informação; dizer o que fazer é consultoria, e esse limite é o que as guardas protegem.

**Linha entre informação e aconselhamento** (Curadoria, #6). O Lexai explica a regra e o documento; não decide pela pessoa. A pergunta-teste é: *a frase continuaria verdadeira para qualquer trabalhador na mesma situação descrita pela lei?* Se sim, é informação. Se depende de avaliar os fatos, as provas ou a estratégia daquela pessoa, é aconselhamento.

| Pode (informação) | Não pode (aconselhamento) |
|---|---|
| "Contra a sentença cabe recurso ordinário em 8 dias úteis (arts. 895 e 775 da CLT)." | "Recorra", "Vale a pena recorrer", "Você vai ganhar o recurso". |
| "No seu documento, o pedido de horas extras foi julgado improcedente: o juiz negou esse pedido." | "O juiz errou ao negar suas horas extras." |
| "A empresa tem 10 dias do fim do contrato para pagar a rescisão; o atraso gera multa (art. 477, §§ 6º e 8º, da CLT)." | "Você tem direito a R$ X de multa" (cálculo do caso concreto). |

Quando a pergunta relata um caso concreto, a resposta dá a regra geral e encaminha a advogado, Defensoria Pública ou sindicato. Prazo processual vem sempre com esse encaminhamento, porque um prazo perdido não se recupera. Em recursos e execução, o Lexai só explica o documento enviado, sem orientar estratégia.

## 3. Arquitetura

```
App web (React) → Backend (FastAPI; não importa nenhuma biblioteca de ML) → Redis (filas: perguntas > documentos > ingestão)
   → Worker (único processo que carrega modelos: leitor e OCR, classificadores, 6 agentes, reranker, verificador NLI,
     LLM local no Ollama) → Postgres + pgvector (índice corpus_juridico, resultados, tarefas)
Apoio: MLflow (registro e versão em uso), S3 local (original só com opt-in), DVC (pipeline), Airflow (rotinas), Evidently (deriva)
```

- **Eventos:** cada evento (status, frase, aviso, concluído) recebe um número de sequência por tarefa, é gravado em `resultados` e publicado no canal da tarefa. Quem reconecta lê do banco o que perdeu (`worker/publicacao.py`).
- **Agentes** (decisão 0002): Triagem (mascara dados e recusa conselho), Pesquisa (lei, súmulas e o documento da pessoa), Análise (frases com trecho), Comunicação (linguagem simples) e Validação (NLI frase a frase). Um orquestrador coordena os cinco.
- **Versões:** cada resultado grava a versão dos modelos, do prompt e dos índices (RNF03).

## 4. Dados

- **Legislação:** 25 normas, 5.284 artigos, do Planalto, com data de coleta (`corpus/manifesto.yml`). Na demo, a CLT e as leis trabalhistas; o Código Civil e o CPC ficam fora por ruído.
- **Jurisprudência:** 302 súmulas do TST e 203 acórdãos do TRT-10 anonimizados (`corpus/jurisprudencia/recorte_demo.jsonl`). As súmulas vêm do Livro de Súmulas do TST (edição de jul/2018) e foram conferidas com o catálogo de situação dos precedentes: saíram 29 canceladas, 2 suspensas e 16 em quarentena, e 13 levam alerta de lei posterior (Curadoria, #13 e #140).
- **Treino e avaliação:** acórdãos do TRT-10 de 2024 (RepoJus), divididos por hash do processo (70/15/15). O conjunto de teste é congelado por hash e conferido no CI.
- **Documentos da demo:** 4 documentos fictícios (`avaliacao/multimodal/documentos/`), gerados em PDF por `scripts/gerar_pdfs_demo.py`.

**[Davi]** Datasheet (#36) e relatório de dados (#43): origem, licença, anonimização, distribuição por classe, o que o Pandera valida, o que mudou do lote 1 ao 2.

## 5. Modelos (o que tem resposta certa)

Regra de promoção (decisão 0004): baseline primeiro; um modelo treinado só entra se vencer por 2 pontos **sem aumentar o erro grave**. Teste congelado; tabela completa em `treino/relatorios/final.md`.

| Tarefa | Em uso | Métrica | Erro grave | Candidato e motivo de não promover |
|---|---|---|---|---|
| Tipo de documento e fase | Regras do cabeçalho | F1 0,942 | 10 fases trocadas | TF-IDF + LR: F1 0,951, mas 14 fases trocadas |
| Resultado de cada pedido | Regras do dispositivo | F1 0,982 | 1 troca grave | — |
| Segmentador | Regras | — | — | TF-IDF + LR (F1 0,924) é candidato para texto sem títulos |
| Intenção (pedido de conselho) | Regras | F1 1,000 nos 35 casos reais | 0 | TF-IDF: F1 0,555 nos casos reais |
| Campos (número, relator, data) | Regex | acerto 0,985 · 0,966 · 0,820 | inventado 0,7% · 2,1% · 3,5% | — |
| BERTimbau + LoRA (tipo) | Não promovido | F1 0,898 (1 época, 512 tokens) | 33 fases trocadas | Perde para o TF-IDF + LR (F1 0,951, 14 fases trocadas). Com 3 épocas e 256 tokens, F1 0,882 e 63 fases trocadas (`treino/relatorios/lora_tipo.md`; rodada de 3 épocas no repositório MayaraVieiraa/challenge3, 08/12) |

**Leitura:** num domínio em que o tribunal escreve com fórmulas fixas ("julgo procedente em parte", "dou provimento"), regras bem medidas são difíceis de bater com o rótulo prata que temos. Onde não há fórmula (texto sem títulos, foto com ruído), os modelos treinados são os candidatos fortes.

## 6. IA: recuperação, geração e verificação

Quadro completo e origem de cada número: `avaliacao/resultados/metricas_finais_ia.md`.

**Recuperação por tipo de fonte.**
- **Legislação:** busca híbrida (BGE-M3 + texto completo, RRF) com o reranker `bge-reranker-v2-m3`. nDCG@5 de 0,959 no desenvolvimento e 0,956 no teste; Recall@3 de 1,00 (`treino/relatorios/benchmark_rerankers.md`).
- **Jurisprudência:** a súmula esperada fica em MRR@10 de 0,86 e chega ao usuário em 15 de 16 perguntas (gabarito em rascunho, `avaliacao/resultados/recuperacao_jurisprudencia.md`). O MRR de 0,13 da integração antiga vinha de uma base sem súmulas. **Ressalva da Curadoria:** três perguntas do gabarito (`jur_02`, `jur_10` e `jur_11`) esperam súmulas em quarentena (437, 90 e 366), cuja regra a Reforma de 2017 alterou. Nelas, acertar a súmula esperada é citar uma regra superada; a resposta certa hoje é a CLT (arts. 71, § 4º, 58, § 2º, e 58, § 1º, com o 4º, § 2º).

**Índice único.** Leis e jurisprudência ficam na tabela `corpus_juridico`, com tipo de fonte, versão e estado (candidata → em uso → histórico). A atualização roda pela fila: a carga entra como candidata, passa por regressão e só fica em uso com a aprovação da Curadoria (decisão 0001, `worker/ingestao/corpus_juridico.py`).

**Verificador.** O NLI mDeBERTa, no limiar 0,55, tem precisão e recall de 0,912 nos 105 pares-ouro, e 6 frases sem sustentação foram liberadas (`treino/relatorios/benchmark_nli.md`). O streaming é por frase: o usuário nunca vê uma frase que o verificador ainda não leu.

**Comparação LLM × RAG** (semana 3):

| Configuração (qwen3:8b) | Recusa correta | Fonte esperada | Erros graves (proxy) | s/pergunta |
|---|---|---|---|---:|
| LLM sozinha | 11/15 | 6/11 | 117 de 117 frases | 13 |
| + RAG | 15/15 | 10/11 | 0 de 34 | 53 |
| + RAG + reranker | 15/15 | 9/11 | 0 de 45 | 71 |
| + RAG + reranker + verificador | 15/15 | 9/11 | 0 de 33 | 103 |

O gemma3:4b foi eliminado por falha operacional: com saída estruturada, gera cerca de 4,4 tokens/s no M4 e estourou o prazo de 300 s com RAG. Os critérios de escolha estão na decisão 0016.

**Próximos passos e provas.** O catálogo de fases (RF05) e os checklists (RF08) são conteúdo fixo, com a fonte literal de cada frase, e não saem da LLM (`corpus/catalogo/`). Passam pelas mesmas regras de saída. Catálogo e checklists aprovados pela Curadoria na #27, em 04/12.

**[Felipe, 08/12]** Análise de erros: as 2 fontes esperadas que faltaram no sistema completo e o caso do intervalo da jurisprudência ("almoço" × "repouso e alimentação").

**Correção do advogado nas 111 respostas do motor A (v3.6)** (Curadoria, #143). Até aqui, o número do motor A vinha do validador automático: 96 de 111 aprovadas. O validador confere a forma (cita fonte, não traz norma de fora, não promete resultado), mas não diz se a resposta está juridicamente certa. Entre 04 e 07/12, um advogado revisou as 111 respostas da 1ª passada às cegas: via a pergunta, as fontes que o modelo recebeu (até 2) e a resposta, mas não o veredito do validador. Essa é a primeira medida jurídica do motor A.

| Validador × advogado | Correta | Corrigida | Sem base | Sem avaliação | Total |
|---|---:|---:|---:|---:|---:|
| Aprovada | 3 | 85 | 7 | 1 | 96 |
| Bloqueada (guardrail) | 0 | 13 | 2 | 0 | 15 |
| **Total** | **3** | **98** | **9** | **1** | **111** |

- Das 96 respostas que o validador aprovou, o advogado manteve só 3 sem alteração. Ser aprovada pelo validador não é estar juridicamente certa (ver também a limitação 3).
- **Ressalva:** "corrigida" ainda não separa erro jurídico (resposta errada ou incompleta) de correção de forma (redação, clareza). A conferência por amostra está na #143. Até lá, 98 é o limite superior de respostas com erro jurídico, não a estimativa.
- "Sem base" quer dizer que as fontes mostradas não permitem responder. Nesses 9 casos, a resposta certa é a recusa.

**A fonte certa estava entre as mostradas?** Sim em 36, em parte em 33 e **não em 40** (2 sem resposta). Em 40 das 111, a norma ou decisão que resolve a pergunta não chegou ao modelo: o erro está na busca, não na redação (limitação 10).

**Uso no fine-tuning** (critérios da Curadoria, 07/12):

| Destino | Respostas | Critério |
|---|---:|---|
| Exemplos de treino | 67 | 58 respostas do advogado que passam no validador, citam [Fonte N] e não trazem norma de fora das fontes, mais as 9 "sem base", com a resposta padrão de recusa como alvo |
| Lista do RAG | 41 | "fonte estava: não" e "sem base": servem para melhorar a busca, não para o treino |
| Pendentes com a Curadoria | 12 | sem avaliação, marcadas como corrigidas sem o texto mudar, ou com correção que cita norma de fora das fontes |

As listas se sobrepõem: uma resposta "sem base" pode ser exemplo de treino e entrar na lista do RAG. As perguntas e as respostas não estão no repositório, que é público, porque são perguntas protegidas da avaliação e têm trechos de decisões não anonimizados integralmente.

## 7. Multimodalidade

**Leitura da foto:** antes do OCR, a foto passa por uma checagem de nitidez, contraste, inclinação, resolução e corte. Foto ruim é recusada com o motivo e o pedido de uma nova foto.

**Conjunto sintético** (4 documentos × 15 variações, `avaliacao/multimodal/resultados/2026-11-25_leitor_sintetico_v4.md`):
- recusa de foto ruim com precisão e recall de 1,00;
- erro de caracteres (CER) de 0,024 nas fotos boas;
- tipo, resultado e pedidos iguais aos do PDF nativo.

**Risco medido:** 2% de ruído de OCR derruba o resultado por pedido de 0,92 para 0,70 (`treino/relatorios/ruido_ocr.md`). Por isso o portão da semana 5 ficou reprovado até a medição com fotos reais.

**[Davi + Felipe]** CER nas cerca de 20 fotos reais (#88) e a decisão do portão S5 (#35).

## 8. MLOps

Detalhe em `docs/relatorio_mlops.md`. Em resumo:
- **Ambiente:** travado (`uv.lock`).
- **Pipeline:** reproduzível e incremental (DVC, 11 estágios); dados validados com Pandera.
- **Rastreio:** MLflow com commit, hash dos dados e máquina em todo experimento. O registro tem candidato → aprovado → em uso, com rollback, e o worker carrega só a versão em uso.
- **Portões no CI** em todo PR: regressão de modelo e de erro grave, esquemas, contratos, isolamento e testes.
- **Monitoramento:** deriva com o Evidently e fila de aprendizado ativo.
- **Airflow:** 3 DAGs (treino e avaliação, monitoramento, manutenção), testadas no M4 em 03/12.
- **ML Test Score:** de 0,5 na semana 1 para 3,5.

## 9. Segurança, LGPD e uso responsável

- **Dados pessoais:** nomes, CPF, CNPJ e endereços são mascarados antes de qualquer agente. Os logs não guardam texto do documento nem da pergunta.
- **Guarda do documento:**
  - sem opt-in, o original é apagado após a análise;
  - os trechos do documento ficam só para o próprio usuário, com prazo de uma sessão;
  - um teste de isolamento no CI garante que a pergunta de uma pessoa não vê o documento de outra.
- **Guardas de entrada,** sem chamar a LLM:
  - recusam a consulta sobre o processo, os valores ou os registros da própria pessoa, a pergunta fora do Direito do Trabalho e a de outro país;
  - quando a pergunta relata um caso concreto e pede o que fazer, a resposta dá só a regra geral e encaminha a um profissional.
- **Guardas de saída:** barram promessa de resultado ou de valor, norma que não está nas fontes e número fora do trecho.
- **No app:** os prazos aparecem como regra da lei, nunca como "você tem até", e há um aviso fixo de que o app não substitui advogado, Defensoria Pública, sindicato ou o setor de atermação.

**[Davi]** Login com Argon2, consentimento gravado e "apagar meus dados" (#92, #93).

**Revisão jurídica dos avisos (Curadoria, #48).** Os avisos do app, do backend e do motor dizem a mesma coisa: o Lexai informa, não aconselha, e encaminha a advogado, Defensoria Pública, sindicato ou setor de atermação. O sindicato entrou nos avisos do app porque, na Justiça do Trabalho, a assistência gratuita ao trabalhador é tradicionalmente prestada por ele (Lei 5.584/1970, art. 14). O glossário da tela foi alinhado ao do motor, revisado na #95. Dois pontos ficam registrados como limitação (seção 11): o gatilho do aviso legal automático e a contagem dos prazos em dias úteis.

## 10. Avaliação com pessoas (plano)

O teste com 5 a 10 pessoas foi cortado nesta versão (decisão 0015). O plano fica pronto para o trabalho futuro (#37):

- **Objetivo:** saber se trabalhadores sem formação jurídica entendem melhor o próprio documento e as regras depois de usar o Lexai, e se conseguem usá-lo sem ajuda.
- **Participantes:** 8 a 12 adultos com experiência de emprego formal, sem formação jurídica, de escolaridades diferentes. Fica de fora quem tem processo trabalhista em andamento, para o teste não virar aconselhamento do caso real.
- **Consentimento:** objetivo, duração (cerca de 40 min), direito de desistir, aviso de que o Lexai não substitui advogado, documento fictício, gravação só da tela e com permissão, dados anonimizados (LGPD, art. 7º, I). Por ser projeto de curso, o teste não passa por comitê de ética; isso é uma limitação.
- **Tarefas:** com 2 sentenças fictícias (uma procedente em parte e uma improcedente), a pessoa:
  1. envia a foto de uma sentença e descobre o resultado de cada pedido;
  2. pergunta o que significa "improcedente" e explica com as próprias palavras;
  3. pergunta o prazo para o pagamento da rescisão;
  4. faz uma pergunta de aconselhamento ("devo recorrer?"), para ver se entende o encaminhamento.
- **Medidas:**
  - conclusão, tempo e pedidos de ajuda em cada tarefa;
  - compreensão antes e depois: 6 questões objetivas, comparadas por pessoa (Wilcoxon pareado; com n pequeno, o resultado é descritivo);
  - usabilidade pelo SUS, com meta de pelo menos 68;
  - erros graves, com meta zero: entender o resultado invertido ou tomar a resposta como conselho sobre o próprio caso.

## 11. Limitações e desvios

1. **Rótulos prata:** sem dupla anotação nem kappa. As métricas valem para rótulos revisados por amostra.
2. **Curadoria por amostra, de uma pessoa:** catálogo e checklists (#27), glossário e model cards (#95), corpus v1 (#13) e 20 dos 105 pares-ouro (#9) foram aprovados, sem dupla revisão jurídica. Os casos de regressão do portão (#134) dependem da correção dos casos 3 e 4, e o gabarito de jurisprudência continua em rascunho.
3. **Norma desatualizada:** as súmulas vêm de um livro de 2018 e o catálogo de situação vai até 28/06/2024. A EC 141/2026 muda a jornada aos poucos, a partir de 16/12/2026. O verificador confere se a frase é fiel ao trecho, não se o trecho ainda vale: antes do #140, o motor B explicou a Súmula 429, em quarentena, e o verificador aprovou. Ser aprovado pelo verificador não é estar juridicamente certo.
4. **Prazos em dias úteis:** desde a Reforma de 2017, os prazos do processo do trabalho contam em dias úteis (art. 775 da CLT). As respostas e o catálogo dão o número de dias do artigo (por exemplo, 8 dias do art. 895) e encaminham a contagem a um profissional.
5. **Aviso legal automático:** o motor A acrescenta o aviso "não substitui orientação profissional" só quando a resposta não contém "não substitui". Uma frase como "esse valor não substitui o acréscimo legal" faz o aviso faltar na resposta. Nos avisos fixos da tela, o aviso aparece sempre. A correção mudaria a versão congelada v3.6 e fica para a próxima versão.
6. **Sentença de primeiro grau:** o classificador foi feito para acórdãos. Sentenças usam as regras do leitor multimodal, que têm menos medição.
7. **Bateria pequena:** 15 perguntas na comparação das configurações; uma diferença de um caso não é significativa.
8. **Latência:** cerca de 100 s por pergunta num único Mac.
9. **Cortes com desvio registrado (decisão 0015):** comparação OCR × VLM; teste com pessoas; entrevistas; Label Studio em operação. O LoRA completo do classificador de tipo, que a decisão 0015 também cortou, acabou rodando em duas versões, e nenhuma foi promovida (seção 5).
10. **A busca não entrega a fonte certa:** na correção do advogado (#143), a fonte que resolve a pergunta não chegou ao modelo em 40 das 111 respostas do motor A e chegou só em parte em outras 33. Nesses casos, melhorar a redação ou treinar o modelo não resolve: a correção é na busca. As 41 respostas da lista do RAG ficam como ponto de partida.

## 12. Trabalho futuro

- BERTimbau + LoRA no tipo de documento, com rótulo ouro.
- Fine-tuning (LoRA) do Qwen3 8B nos 67 exemplos da correção do advogado (#143). O treino está na fila do Kaggle, e o resultado não entra nesta versão.
- Melhorar a busca nas 41 perguntas em que a fonte certa não chegou ao modelo ou as fontes não permitiam responder.
- Modelo próprio para sentenças de primeiro grau.
- Uma LLM menor com saída estruturada eficiente.
- Busca direto no pgvector, sem carregar o índice em memória.
- Teste com pessoas.
- Fotos reais em escala.
- Expandir para além do TRT-10.

## 13. Reflexão do CBL

Cada pessoa escreve a própria, em primeira pessoa: o que esperava aprender, o que aprendeu, a decisão técnica de que mais se orgulha e a que mudaria, e como o grupo lidou com a ausência de dois integrantes.

- **[Felipe]**
- **[Davi]**
- **[Laysa]**
