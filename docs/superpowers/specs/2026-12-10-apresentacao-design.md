# Apresentação final do Lexai: desenho

Data: 10/12/2026 · Felipe, com o Claude. Issue: #91.

## Intenção

A banca de 15/12 (Turma 2) dá **15 min de apresentação e 10 min de perguntas**. Ela avalia 8 critérios (problema e proposta,
arquitetura, demonstração, produção/automação/custo, monitoramento/drift/retreino, avaliação e resultados, respostas às
perguntas, comunicação e tempo) com uma rubrica de 0 a 3. O deck precisa contar uma história só, do problema ao resultado,
e cobrir cada critério da rubrica. O nível 3 é o ideal, mas não é obrigatório: onde não o alcançamos, o slide
deixa o nível 2 inequívoco (o que a rubrica pede para o 2 aparece inteiro) e diz com franqueza o que falta para o 3. Os slides vão aos mentores **até sex 11/12** e rodam num computador da
organização, não no nosso.

## Objetivos, não objetivos e o que seria um fracasso

- **Objetivos:** um slide (ou par de slides) para cada critério da rubrica, com a evidência do nível 3 quando a temos e,
  sempre, a do nível 2; narrativa guiada pela
  Ana (a persona que recebe a sentença) do começo ao fim; 15 min cravados no ensaio; notas do apresentador em cada slide;
  slides de reserva para as perguntas.
- **Não objetivos:** mostrar todo o histórico semana a semana; detalhar cada modelo; demo ao vivo dependendo do servidor.
- **Fracasso, mesmo com o deck pronto:** passar de 15 min; slide com parágrafo; número sem fonte ou diferente do relatório;
  esconder limitações (a rubrica premia a franqueza); a demo falhar na frente da banca.

## Restrições

- Prazo: versão final enviada sexta 11/12. Depois disso, só correção de erro.
- Computador da organização: o deck precisa abrir sem instalar nada (link do GitHub Pages e PDF de reserva).
- Cada resposta do Lexai em produção leva cerca de 2 min: a demo ao vivo não cabe em 15 min.
- Quem apresenta cada parte ainda está em definição: o deck se divide em **3 blocos de cerca de 5 min**, sem nomes.
- Números só do repositório (`docs/relatorio-final.md`, `treino/relatorios/`, `avaliacao/resultados/`) ou medidos no servidor,
  com a origem nas notas do apresentador.

## Abordagens consideradas

| Abordagem | Troca | Decisão |
|---|---|---|
| **A. Marp** (Markdown → HTML e PDF na CI, publicado no Pages) | Texto editável por PR; diagramas como SVG; menos liberdade visual | **Escolhida pelo Felipe** |
| B. reveal.js | Mais controle visual e animação; HTML à mão, pior para o grupo editar; PDF fraco | Descartada |
| C. Google Slides exportado | Edição conjunta fácil; fica fora do repositório; o Pages só serviria um PDF | Descartada |

## Como fica

**Arquivos** (pasta nova `apresentacao/`):
- `slides.md`: o deck em Marp, com notas do apresentador (comentários HTML) em todo slide;
- `tema.css`: tema próprio (cores do app, tipografia legível em projetor, tabela e destaque de número);
- `img/`: diagramas em SVG feitos à mão (arquitetura, fluxo dos agentes, ciclo de MLOps), gráficos gerados por script e
  capturas de tela;
- `graficos.py`: gera os gráficos (SVG) a partir dos números do relatório, para não digitar número em imagem;
- `demo/`: o vídeo da demo e o script que o grava.

**Publicação:** workflow `.github/workflows/apresentacao.yml`. Em push na `main` que mexe em `apresentacao/**` (e à mão), roda
o `marp-cli`, gera `index.html` e `lexai-apresentacao.pdf` e publica no GitHub Pages (`actions/deploy-pages`). O Pages é
ativado no repositório com origem "GitHub Actions". O link vai aos mentores com o PDF anexado.

**Demo:** vídeo de cerca de 90 s, gravado em produção (Azure) com o Playwright e acelerado, mostrando o fluxo principal; no
slide, o endereço de produção e um QR code. Erros e modo degradado entram como capturas de tela. Sem `ffmpeg` nesta
máquina, a aceleração usa o próprio Playwright (gravação de trechos) ou um `ffmpeg` estático baixado; se o vídeo não sair
bom, o plano B é uma sequência de capturas.

## Roteiro (17 slides, 15 min)

Bloco 1, cerca de 5 min: problema, proposta e arquitetura

| # | Slide | Critério | Evidência para o nível 3 |
|---|---|---|---|
| 1 | Capa: "Seu processo trabalhista explicado, frase a frase, com a fonte" | — | Os cinco integrantes (Felipe, Davi, Laysa, Mayara, João), link e QR |
| 2 | O problema: a Ana recebe uma sentença e não entende | 1 | Personas Ana, Rafael e Mariana; trecho real de juridiquês |
| 3 | Proposta e critério de sucesso | 1 | Explica sem aconselhar; critérios: **0 erro grave**, **toda frase com fonte**, **recusa correta de conselho**, compreensão (SUS ≥ 68, plano) |
| 4 | Por que ML e LLM, e onde não | 1 | LLM sozinha: 11/15 recusas e 117 de 117 frases sem fonte; o que tem resposta certa fica com regras e ML medidos; impacto esperado |
| 5 | Arquitetura (diagrama) | 2 | App → backend sem ML → fila → worker → Postgres/pgvector; ML e LLM marcados com cores diferentes; MLflow, Airflow, MinIO |
| 6 | Fluxo de uma pergunta | 2 | Triagem → Pesquisa → Análise → Comunicação → Validação (NLI), streaming por frase |

Bloco 2, cerca de 5 min: decisões, demo e produção

| # | Slide | Critério | Evidência para o nível 3 |
|---|---|---|---|
| 7 | Decisões e alternativas | 2 | Tabela de 5 a 6 linhas: escolhida × alternativa × por quê (decisões em `docs/decisoes/`) |
| 8 | Demo (vídeo) | 3 | Fluxo principal em produção; QR do endereço |
| 9 | Quando dá errado | 3 | Pedido de conselho recusado; foto ruim recusada com motivo; modo sem LLM |
| 10 | Produção e automação | 4 | 8 contêineres; CI (lint, contratos, isolamento, testes, DAGs, frontend); imagens no GHCR; `deploy.sh`: backup → pull → up → /ready → smoke → rollback; online (fila) × batch (ingestão, avaliação) |
| 11 | Custo e construir × comprar | 4 | VM e LLM por mês e por pergunta; alternativas (M4 local, AWS, Oracle gratuito); comprar um assistente pronto × construir o RAG com fonte |

Bloco 3, cerca de 5 min: operação, resultados e limites

| # | Slide | Critério | Evidência para o nível 3 |
|---|---|---|---|
| 12 | Monitoramento e drift | 5 | Logs JSON sem dado pessoal; métricas; alertas do Airflow; deriva diária (Evidently); MLflow |
| 13 | Ciclo de vida do modelo | 5 | `lexai_motor`: avalia os dois motores → portão → aprovação humana → promoção → smoke (canário) → rollback; retreino semanal (DVC) e aprendizado ativo; captura da execução real |
| 14 | Resultados contra o baseline | 6 | Gráfico das 4 configurações (LLM sozinha como baseline): recusa, fonte, erros graves, latência |
| 15 | Modelos e componentes | 6 | Regras × treinados (F1 e erro grave), NLI 0,912, nDCG@5 0,956 |
| 16 | Análise de erros e limitações | 6 | Correção do advogado nas 111 respostas; em 40 a fonte certa não chegou; ligação com os critérios do slide 3; o que foi cortado |
| 17 | Encerramento | 8 | O que aprendemos em uma frase; QR; "perguntas" |

**Reserva (depois do 17), para as perguntas:** detalhes de recuperação, NLI, LoRA, LGPD e privacidade, decisões de MLOps e
custos detalhados.

**Lacunas assumidas:** onde o nível 3 não é alcançado, o slide garante o 2 e nomeia a lacuna. Não há teste A/B nem shadow em produção. O slide 13 apresenta o portão offline entre os dois motores e
o smoke com rollback como canário de uma requisição, e diz isso com clareza.

## O que fica para quem constrói

- O custo por pergunta precisa ser medido: tokens do smoke × preço do modelo no OpenRouter, mais a VM por mês.
- A captura do Airflow e o `lexai-motor` no MLflow dependem da execução do `lexai_motor` iniciada em 10/12; sem ela, o slide 13
  usa o grafo do DAG e diz que a execução está em andamento.
- Visual: dataviz para os gráficos; contraste para projetor; no máximo cerca de 25 palavras por slide fora de tabela.
- A #91 é atualizada com este roteiro, o prazo de 11/12 e a rubrica; o documento do plano tem o cronograma corrigido.
