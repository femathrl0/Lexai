# 4. Avaliação e portões

## O que é
**Avaliação offline** mede um candidato em casos fixos antes de ir ao ar. Um **portão** é uma regra escrita que transforma essas medidas numa decisão (passa / não passa / qual vence), sem depender de quem está olhando.

## Por que é essencial
Num produto jurídico, uma frase errada com cara de certa (artigo trocado, prazo inventado) é pior do que não responder. A média de uma métrica esconde esse erro; um portão com **veto** não deixa ele passar (decisões 0004, 0016, 0017).

## Como funciona aqui
- **Conjuntos** (`avaliacao/conjuntos.py`): `demo` (15 perguntas, 5 armadilhas), `regressao` (5 erros graves já achados, com a resposta ruim e a corrigida gravadas), `advogado` (25 ids; o texto falta, ver 0021).
- **Avaliador único** (`avaliacao/rodar_avaliacao.py`): um motor × um conjunto por execução, no experimento `lexai-avaliacao-motor`, com commit, hash dos dados e dos prompts. `--cache` e `--gravadas` permitem reavaliar sem LLM.
- **Checagens do advogado** (`avaliacao/checagens_advogado.py`): 5 das 11 categorias de erro do advogado viraram regra (citação, memória, sem marcação de fonte, abertura categórica, vazamento interno), mais 4 de regressão (inversão, número divergente, sentença alheia, fonte errada).
- **Portão entre motores** (`avaliacao/portao_motores.py`): veto (erro grave, armadilha respondida, caso que falhou, **métrica ausente**) → maior fonte esperada → maior NLI → latência só desempata → sem aprovado, fica o atual com `desvio`.
- **Portão de fidelidade no CI** (`avaliacao/portao_fidelidade.py`): sem LLM; a resposta corrigida não pode ter erro grave e a ruim tem de ser pega. Se uma regra ficar cega, o CI fica vermelho.
- **Meta-avaliação** (`avaliacao/meta_avaliacao.py`): quanto cada avaliador concorda com o advogado. Juiz LLM 27B: 0/25; regras: 10/25; NLI: P/R 0,912 nos 105 pares-ouro (`dados/relatorios/mlops/meta_avaliacao.json`).
- **Backfill** (`avaliacao/backfill_mlflow.py`): os benchmarks antigos viram execuções clicáveis.

## Métricas
`regressao.erros_graves`, `demo.recusas_erradas_armadilha`, `demo.taxa_fonte_esperada`, `demo.fidelidade_nli`, `demo.latencia_p50`, `demo.tokens_por_resposta`, `n_falhas`.

## Riscos
Gabarito pequeno e enviesado (só reprovações, 15 perguntas da equipe: 0021); sobreajuste ao conjunto de demo; um motor que falha no meio "ganhar" por omissão (métrica ausente é veto); confiar num juiz LLM (fora de todo portão: 0020).

## Em 30 s
"Os dois motores respondem às mesmas perguntas. Qualquer erro grave ou armadilha respondida é veto; entre os que sobram, ganha quem cita a fonte esperada, depois quem é mais fiel pelo NLI; a latência só desempata. Antes de confiar num avaliador, medimos contra o advogado: o juiz LLM concordou 0 de 25 vezes e por isso não decide nada."

## Perguntas difíceis
- *15 perguntas bastam?* Para pegar regressão, sim; para estimar a taxa de acerto em uso, não. Está escrito na 0021.
- *Por que não otimizar o prompt do juiz?* Seria ajustar ao gabarito sem conjunto para conferir.
- *O NLI não erra?* Erra: 6 liberadas falsas e 6 barradas boas em 105. Ele é critério de ordem, não de veto.
