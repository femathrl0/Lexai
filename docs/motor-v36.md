# Motor v3.6: como funciona e como evoluiu

Autora: Laisa (@paiva-l). Código em `worker/evidencia/`, vindo de `paiva-l/lex_clt.ai` (`ca77933`). Issue #133.

## Em 1 minuto

- O motor v3.6 responde perguntas trabalhistas **só com o que encontra na base**, que tem 3 partes:
  - a legislação, já com a EC 141/2026;
  - decisões dos tribunais trabalhistas;
  - súmulas, orientações jurisprudenciais (OJs) e temas repetitivos do TST.
- **Funcionamento:**
  1. busca as fontes;
  2. o modelo (Qwen3 8B) escolhe **até 2**;
  3. redige a resposta citando cada fonte como `[Fonte N]`;
  4. um **validador por regras** confere a resposta.
- **Quando o validador bloqueia,** o motor tenta, nesta ordem:
  1. buscar a norma que faltou e reescrever;
  2. passar a mesma tarefa a outro modelo (Llama 3.1 8B);
  3. dar uma resposta segura que encaminha a pessoa a um advogado, à Defensoria ou ao sindicato.
- **O que a v3.6 acrescentou:** quando há indício de que a busca não trouxe a regra principal, o modelo pode pedir uma busca extra, com a ferramenta `buscar_fontes`.
- **Resultado medido** (1ª tentativa de resposta, antes da reescrita e do outro modelo):
  - 96 de 111 perguntas da curadoria aprovadas pelo validador;
  - 19 de 20 perguntas externas aprovadas.
- **Congelamento:** a versão é congelada por hash e só muda com um erro concreto apontado pelo juiz ou pelo advogado.

## 1. O caminho de uma pergunta

| # | Etapa | O que acontece | Arquivo |
|---|---|---|---|
| 1 | Entrada | Classifica a pergunta. Fora do escopo, institucional, consulta sobre um caso individual ou de outra jurisdição recebe uma resposta fixa, sem LLM. | `guardas.py`, `stracting.py` |
| 2 | Busca | Nas 3 bases: busca por significado (BGE-M3) + busca por palavras (com IDF), fundidas por RRF (k=60); reordenação pelo `bge-reranker-v2-m3`; 3 fontes de cada base. Sinônimos jurídicos ("13º" = "gratificação natalina"). Súmulas afetadas por lei posterior chegam com um alerta. | `recuperador.py`, `sinonimos.py` |
| 3 | Escolha | O modelo recebe as 9 fontes e escolhe **até 2**, em JSON, preferindo nesta ordem: lei → precedente do TST → decisão de caso concreto. Também diz o que as fontes **não** cobrem (`nao_coberto`). | `duas_etapas.py` |
| 3a | Busca extra (v3.6) | Só quando há **gatilho**: nenhuma lei entregue é a regra geral (só leis de categorias, como rural ou doméstico), ou uma decisão cita um artigo de código que não veio. Aí o modelo pode chamar `buscar_fontes`. Se declarar uma falta sem buscar, o motor **insiste uma vez**. | `ferramentas.py`, `busca_ferramenta.py` |
| 4 | Redação | O modelo escreve só com as 2 fontes escolhidas, com o prompt v3 (regras 16 a 25) e a regra 26 ("as fontes não tratam deste ponto" em vez de completar de memória). A resposta aparece enquanto é escrita (streaming). | `explicador.py`, `prompts/explicador/v3.md`, `servico.py` |
| 5 | Validador v3 | Regras, sem LLM. **Bloqueia** quando a resposta: cita norma que não está nas fontes; cita fonte inexistente; não tem `[Fonte N]`; ou atribui à fonte um dispositivo que ela não traz. **Avisa** quando a resposta: cita súmula cancelada; omite o alerta de lei posterior; trata como regra um tema ainda sem tese. | `guardas.py` |
| 6 | Segunda passada | Se bloqueou: o texto mostrado some; o motor busca a norma citada fora das fontes, troca uma das 2 fontes por ela e pede a reescrita. | `complementar.py`, `revisao.py` |
| 7 | Fallback | Se ainda bloquear: o Llama 3.1 8B recebe o mesmo pedido. Só fica se passar no validador. | `servico.py`, `clientes_llm.py` |
| 8 | Resposta segura | Se nada passar: encaminha a pessoa a um advogado, à Defensoria ou ao sindicato e mostra as fontes encontradas. | `explicador.py` (`RESPOSTA_SEGURA`) |

**Modelo e opções:** `qwen3:8b-q8_0`, temperatura 0, semente 42, contexto de 16.384 tokens, sem modo de raciocínio. O pedido não é truncado: se não couber na janela, nem é enviado (`context_window.py`). O registro de cada pergunta não guarda o texto da pergunta nem o da resposta (`observabilidade.py`).

## 2. Evolução da v1 à v3.6

Todas as versões foram medidas nas mesmas 111 perguntas da curadoria, que passam pelo LLM, no Kaggle (GPU T4). "Bloqueadas" = reprovadas pelo validador v3.

| Versão | O que mudou | Por quê (o número) | Resultado |
|---|---|---|---|
| **v1** (linha de base) | Busca em 2 bases (legislação + decisões), 3 + 3 fontes, prompt do grupo. | — | 34 bloqueadas; 21 sem nenhum `[Fonte N]`. O **advogado revisor** reprovou as 25 respostas que avaliou às cegas. O juiz (Gemma 3 27B) concordou com ele em só 10 de 25. |
| **v3** | Prompt v3 com as regras 16 a 23 (citar só o que está na fonte, sem completar de memória, `[Fonte N]` obrigatório) e o validador v3. | Diagnóstico do advogado nas 25 respostas: 18 com citação errada, 17 com regra distorcida e 11 com conteúdo de memória. | Bloqueadas: 34 → **8**; sem `[Fonte N]`: 21 → 1. |
| **v3.1** | Legislação com a EC 141/2026 (jornada de 40 h e dois dias de repouso) e regra 24. | Lei nova, de 2026. | 13 bloqueadas. É variação do modelo: só 1 resposta saiu idêntica à v3. |
| **v3.2** | **Precedentes do TST como 3ª base** (`lex_precedentes`) e regra 25 (citar súmula/OJ pelo nome). | Em 8 das 25 respostas, faltava súmula ou tema do TST. Misturada aos 303 mil trechos de acórdãos, a súmula certa ficava além da 100ª posição. | A busca passou a entregar **7 de 7** precedentes apontados pelo advogado; 19 bloqueadas. |
| **v3.3** | Regra 25 reescrita (a lei posterior prevalece sobre o precedente anterior), alerta de lei posterior em 15 súmulas/OJs e nota do divisor 220 da LC 150. Segunda passada. | Todas as súmulas da base são anteriores à Reforma de 2017 e à EC 141. | Respostas que avisam a mudança de lei: 2 → 6 de 11. Bloqueadas: 16; **6** depois da segunda passada. Problema: 77 respostas citavam mais de 2 fontes. |
| **v3.4** | **Duas etapas:** escolher até 2 fontes e depois redigir; regra 26. | Com 9 fontes no pedido, a resposta misturava tudo. | Nenhuma resposta com mais de 2 fontes; 15 bloqueadas. Problema: só 18 de 222 fontes escolhidas eram precedentes. |
| **v3.5** | Ordem de preferência na escolha (lei → precedente → decisão) e índice das fontes com as marcas de vigência. | Precedentes quase nunca eram escolhidos. | Precedentes escolhidos: 18 → 58; precedente do advogado: 6 de 7. **7 bloqueadas** depois da segunda passada. Congelada em 24/11. |
| **v3.6** | Ferramenta `buscar_fontes` na escolha, com **gatilho**, **pistas** tiradas das fontes, **insistência** e limpeza do `nao_coberto`. | Teste ao vivo: no adicional noturno, a busca trouxe os artigos do rural, da mulher e da doméstica, e não o **art. 73 da CLT** (regra geral). A resposta generalizou e o validador aprovou. | Empata com a v3.5: **96/111** e **19/20** aprovadas na 1ª passada. A ferramenta foi chamada em 13 perguntas, achou a norma pedida em todas, e 5 fontes novas foram escolhidas. **Congelada em 03/12.** |

**Variantes da v3.6 descartadas** (aprovadas na 1ª passada, de 111 / de 20):

| Variante | 111 | 20 |
|---|---|---|
| v3.5, referência | 96 | 19 |
| ferramenta em todas as perguntas | 93 | 16 |
| gatilho + limpeza | 94 | 19 |
| **gatilho + limpeza + insistência (congelada)** | **96** | **19** |

**Lição:** oferecer a ferramenta em todas as perguntas piorou o resultado. O prompt maior mudava a escolha até onde não faltava nada. Por isso a ferramenta só entra quando há indício de falta. Sem gatilho, o pedido é **byte a byte o da v3.5**.

**Evidências** (em `dados/relatorios/integracao/`):

| Assunto | Arquivos |
|---|---|
| Linha de base e diagnóstico do advogado | `juiz/concordancia_humano_27b.csv`, `juiz/diagnostico_especialista_27b.csv` |
| v3 × v1 | `correcoes/validador_v3_antes_depois.png` |
| v3.1 a v3.5 | `correcoes/geracao_v3_*.csv`, `precedentes/geracao_v3_*_comparacao.csv`, `precedentes/revisao_complementar_v3_*.csv` |
| Precedentes na busca | `precedentes/entrega_especialista.csv`, `precedentes/sinonimos_recuperacao.csv` |
| v3.6, pergunta a pergunta | `ferramentas/comparacao_{geracao,externo_01}_v3_6_{ferramentas,gatilho,gatilho2,insistencia}.csv` |

## 3. Por que a versão é congelada e como descongelar

- **Por quê:** o modelo é pequeno e sensível. Uma vírgula no prompt muda a escolha das fontes, e os números acima deixam de valer. O congelamento garante que **o motor em uso é o que foi medido**. É também o "motor A" que o portão do Felipe compara com os agentes (#126).
- **Como:** `worker/evidencia/versao_congelada.json` guarda o **hash de 23 peças**, entre elas:
  - o prompt de sistema e o da escolha;
  - a regra 26;
  - a configuração da busca e a versão da legislação;
  - os modelos de busca e de reranking;
  - o validador, o catálogo de precedentes e os alertas de lei posterior;
  - a ferramenta e o código dos módulos.

  Guarda também o modelo, as opções e os hashes dos pedidos e das respostas das rodadas medidas no Kaggle. A v3.5 continua reproduzível (`versao_congelada_v3_5.json`): o serviço sem o executor de ferramentas é a v3.5.
- **Conferência:** `tests/legado/test_integracao_versao_congelada.py` falha se alguma peça mudar.
- **Para descongelar:**
  1. **Motivo:** só um **erro concreto** apontado pelo juiz 27B ou pelo advogado revisor (decisão da autora). Não vale "pode ficar melhor".
  2. **Mudança:** fazer a mudança e medi-la nas 111 perguntas e nas 20 externas.
  3. **Registro novo:** gerar um registro com **outro nome de versão** (`avaliacao/scripts/registrar_versao_congelada.py`). O registro anterior fica, para a versão antiga continuar reproduzível.

## 4. Limitações conhecidas

- **Aprovado pelo validador não quer dizer correto.** O validador confere a forma: se a norma está nas fontes e se há `[Fonte N]`. Ele não confere o direito.
  - Exemplo: na v3.6, uma resposta sobre o adicional noturno disse que os 50% da convenção "complementam" os 20% legais, o que está errado, e foi aprovada.
  - Faltam o juiz 27B nas respostas da v3.6 e a revisão do advogado.
- **Números de memória passam.** O validador só confere normas citadas pelo número. Percentuais, prazos e horas fora das fontes passam.
  - Exemplo: a Súmula 146 diz "em dobro" e a resposta disse "acréscimo de 100%".
- **Resposta sem nenhuma fonte não é conferida.** Na v3.5 isso não aconteceu nas 111 perguntas, mas pode acontecer com perguntas novas.
- **Busca:** a regra geral às vezes não vem.
  - O art. 73 da CLT não vem para "adicional noturno"; a ferramenta cobre isso só em parte.
  - O art. 7º da CF não vem para "jornada semanal" (FAQ40).
  - A jurisprudência tem MRR baixo (0,13), e o gabarito é estreito.
- **Decisão de buscar:** o Qwen3 8B nem sempre percebe que falta algo. A JUS-033 não buscou nem com a insistência.
- **Ainda não medidos com a v3.6:**
  - a segunda passada e o fallback;
  - o tempo de resposta: cerca de 30 s no Kaggle e de 3 a 9 min numa CPU comum.
- **Aviso legal:** só entra se a resposta não contiver "não substitui". Uma frase como "esse valor não substitui o acréscimo legal" basta para ele não entrar. A correção é procurar o próprio aviso.
- **Quarentena:** 22 enunciados do TST estão em quarentena até a conferência com o livro oficial de súmulas de 2026.

## 5. O que eu faria com mais tempo

1. **Juiz e advogado** nas respostas da v3.6, sobretudo nas 5 com fonte nova. Isso decide se a ferramenta melhora a qualidade, não só o validador.
2. **Validador mais rigoroso:**
   - bloquear quando a resposta cita norma sem nenhuma fonte;
   - alertar para número, prazo ou percentual fora das fontes, aceitando número por extenso e números da própria pergunta.
3. **Busca:** testar as cotas 2+2 × 3+3 × 5+5 e "básico + decisões" × híbrido num conjunto maior de perguntas, junto com a busca por jornada semanal e a EC 141.
4. **Quando o validador bloqueia:** comparar o fallback para o Llama com uma nova geração que informe o motivo do bloqueio.
5. **Migrar a busca para o índice único `corpus_juridico`** (decisão 0001) e medir de novo antes de trocar.
