# 0021 — Gabarito das avaliações e as suas limitações

Data: 06/12/2026 · Felipe (ML, IA e MLOps).

**Contexto.** O portão entre motores (0017) e o portão de fidelidade precisam de um gabarito. A equipe não tem tempo nem especialista para anotar um conjunto novo até 11/12, e o desenho fixou: **ninguém anota nada novo**. O que existe de rótulo é o que já foi produzido no projeto, e cada fonte tem um limite que muda o que os números querem dizer.

**Decisão.** O gabarito é o que já existe, com os limites escritos ao lado de cada número:

| conjunto | de onde vem | o que mede | limite |
|---|---|---|---|
| `demo` (15) | `avaliacao/agentes/perguntas_demo.jsonl`, com fonte esperada e ação esperada | fonte esperada; armadilhas (5: consulta individual, fora do escopo, outra jurisdição, orientar sem aconselhar) | 15 perguntas, escritas pela equipe; mostra regressão, não estima a taxa de acerto em uso |
| `regressao` (5) | `avaliacao/regressao_fidelidade/casos.jsonl`: um caso por erro grave achado (art. 542 no lugar do 895, procedente invertido, ementa como sentença, prazo do art. 477, dispositivo longo removido pelo NLI) | erro grave = veto; a resposta ruim gravada tem de ser pega | só os erros que já apareceram; um erro de tipo novo não é coberto até virar caso |
| `advogado` (25) | revisão do advogado, `dados/relatorios/integracao/juiz/` | categorias de erro viram checagens (`avaliacao/checagens_advogado.py`); meta-avaliação (0020) | **só reprovações**: concordância = especificidade, e a sensibilidade a respostas boas não é medida. 7 das 11 categorias pedem julgamento jurídico e não viraram regra |
| pares-ouro do NLI (105) | calibração de 24/11 | fidelidade da Validação (P/R 0,912 no limiar 0,55) | pares de legislação; jurisprudência e documento do usuário pouco representados |
| corpus | `worker/ingestao/corpus_juridico.py regressao` | recall da busca por versão do corpus | linha de base de 03/12: **recall 0,727** na versão candidata `2026-12-03-8611f237dd25` (`dados/relatorios/mlops/linha_base_corpus_2026-12-03.json`), sem versão `em_uso` para comparar |

**Desvio registrado (Tarefa 11).** O texto das 25 perguntas do advogado não está no repositório; só os ids. Até achá-lo (Postgres do M4 ou `paiva-l/lex_clt.ai`, 08/12), `carregar("advogado")` levanta `ConjuntoIndisponivel`, e o advogado entra **só pela meta-avaliação e pelas checagens**, não como conjunto que os dois motores respondem. Situação em 08/12: _pendente_.

**Alternativa descartada.** Gerar perguntas e respostas de referência com uma LLM para aumentar o conjunto. Seriam rótulos produzidos pelo mesmo tipo de avaliador que a 0020 mostrou discordar do especialista em 25 de 25, e o número maior daria uma confiança que o gabarito não sustenta.
