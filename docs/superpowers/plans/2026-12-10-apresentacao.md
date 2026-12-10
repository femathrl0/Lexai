# Apresentação final do Lexai: plano de execução

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** um deck Marp de 17 slides (mais reserva), com notas do apresentador, publicado no GitHub Pages e em PDF, cobrindo os 8 critérios da banca.

**Architecture:** `apresentacao/slides.md` é a fonte única; diagramas em SVG à mão e gráficos gerados por `apresentacao/graficos.py` a partir de números com origem declarada; um workflow gera HTML e PDF com o `marp-cli` e publica no Pages. Um teste (`tests/apresentacao/test_slides.py`) confere estrutura, notas, imagens e números, e roda no CI do projeto.

**Tech Stack:** Marp CLI (`@marp-team/marp-cli`, versão fixada), Python 3.12 (pytest, matplotlib já no projeto), Playwright (gravação da demo e capturas), GitHub Actions (`actions/upload-pages-artifact`, `actions/deploy-pages`).

**Spec:** `docs/superpowers/specs/2026-12-10-apresentacao-design.md`

## Global Constraints

- 15 min de fala: 17 slides principais, em 3 blocos de cerca de 5 min; sem nome de apresentador nos slides.
- Capa com os cinco integrantes: Felipe, Davi, Laysa, Mayara, João.
- Nível 3 da rubrica quando há evidência; nível 2 sempre inequívoco; lacunas ditas com franqueza.
- Todo número vem do repositório ou de medição no servidor, com a origem na nota do apresentador do slide.
- No máximo cerca de 25 palavras por slide fora de tabela; nenhum parágrafo.
- Abre sem instalar nada: link do Pages e PDF.
- Cores do app (`frontend/src/index.css`): `#153f36`, `#176b58`, `#52665d`, `#dce4df`, `#fff8e9`, alerta `#96362e`.
- Português, sem dado pessoal; documentos da demo são os fictícios de `avaliacao/multimodal/documentos/`.
- Prazo: publicado e PDF pronto até sex 11/12.

## Review Focus

1. Pages serve o deck em `/Lexai/`: caminhos de imagem relativos (`img/x.svg`), nunca absolutos → teste de que nenhum `src`/`![](` começa com `/`.
2. Projetor do auditório: fonte mínima de 24 px no corpo e contraste AA → valores no `tema.css`, conferidos no teste do tema.
3. Vídeo no PDF não toca: o slide da demo tem uma imagem de capa (poster) visível no PDF → teste de que o slide 8 tem `poster=`.
4. Tabelas longas estouram o slide: nenhuma tabela com mais de 7 linhas no deck principal → teste.
5. Número do slide diferente do relatório → `graficos.py` declara a origem de cada número e o teste confere que o valor aparece no arquivo de origem.

---

### Task 1: Esqueleto, tema, teste e publicação

**Files:**
- Create: `apresentacao/slides.md`, `apresentacao/tema.css`, `apresentacao/package.json`, `apresentacao/README.md`
- Create: `.github/workflows/apresentacao.yml`
- Test: `tests/apresentacao/__init__.py`, `tests/apresentacao/test_slides.py`

**Interfaces:**
- Produces: `tests/apresentacao/test_slides.py::slides() -> list[Slide]` (divide por `\n---\n` depois do front matter; `Slide(texto: str, notas: str, reserva: bool)`), usado por todas as tarefas. Slides de reserva começam com `<!-- _class: reserva -->`.
- Produces: `npm run build` em `apresentacao/` gera `dist/index.html`, `dist/lexai-apresentacao.pdf` e copia `img/` e `demo/` para `dist/`.

- [ ] **Step 1: testes de estrutura**
  - `test_17_slides_principais`: `len([s for s in slides() if not s.reserva]) == 17`
  - `test_todo_slide_tem_nota`: toda nota com ≥ 1 linha não vazia
  - `test_capa_tem_os_cinco`: os cinco nomes no slide 1
  - `test_imagens_existem_e_sao_relativas`: todo `![...](x)` e `src="x"` existe em `apresentacao/` e não começa com `/`
  - `test_tabelas_curtas`: nenhuma tabela de slide principal com mais de 7 linhas de corpo
  - `test_texto_curto`: fora de tabela e de nota, no máximo 40 palavras por slide principal (folga sobre as 25 de meta)
- [ ] **Step 2: rodar e ver falhar** — `uv run pytest tests/apresentacao -q` → FAIL (arquivo não existe)
- [ ] **Step 3:** `slides.md` com front matter Marp (`marp: true`, `theme: lexai`, `paginate: true`, `html: true`, `size: 16:9`) e os 17 títulos do roteiro do spec, cada um com nota `<!-- Origem: ... -->` provisória; capa completa. `tema.css` (`/* @theme lexai */`, base `default`, corpo ≥ 24 px, cores do Global Constraints, classes `reserva`, `destaque` para número grande, `lead` para capa). `package.json` com `@marp-team/marp-cli` fixado e scripts `build:html`, `build:pdf`, `build`.
- [ ] **Step 4: rodar e ver passar** — `uv run pytest tests/apresentacao -q` → PASS; `cd apresentacao && npm install && npm run build` → `dist/index.html` e o PDF existem.
- [ ] **Step 5:** workflow `apresentacao.yml`: `on: push` em `main` com `paths: [apresentacao/**]` e `workflow_dispatch`; job `build` (Node 22, `npm ci`, `npm run build`, `actions/upload-pages-artifact` de `apresentacao/dist`) e job `deploy` (`actions/deploy-pages`, `permissions: pages: write, id-token: write`, environment `github-pages`). Ativar o Pages: `gh api -X POST repos/femathrl0/Lexai/pages -f build_type=workflow`.
- [ ] **Step 6: commit** — `git add apresentacao tests/apresentacao .github/workflows/apresentacao.yml && git commit -m "Apresentação: esqueleto Marp, tema, teste e publicação no Pages (#91)"`

### Task 2: Números e gráficos com origem

**Files:**
- Create: `apresentacao/graficos.py`, `apresentacao/img/configuracoes.svg`, `apresentacao/img/modelos.svg`
- Test: `tests/apresentacao/test_graficos.py`

**Interfaces:**
- Produces: `graficos.NUMEROS: dict[str, Numero]` com `Numero(valor: str, origem: str)` (valor como escrito no arquivo de origem, ex. `"0,956"`); `graficos.gerar(saida: Path) -> list[Path]`.
- Consumes: `docs/relatorio-final.md`, `treino/relatorios/final.md`, `treino/relatorios/benchmark_nli.md`, `treino/relatorios/benchmark_rerankers.md`.

- [ ] **Step 1: testes** — `test_numero_aparece_na_origem` (parametrizado em `NUMEROS`: `n.valor in Path(n.origem).read_text()`); `test_gera_os_graficos` (`gerar(tmp_path)` cria `configuracoes.svg` e `modelos.svg`, XML válido).
- [ ] **Step 2: ver falhar.**
- [ ] **Step 3:** `NUMEROS` com, no mínimo: as 4 configurações (recusa 11/15 e 15/15; fonte 6/11, 10/11, 9/11, 9/11; erros graves 117 de 117 e 0; s/pergunta 13, 53, 71, 103), nDCG@5 `0,956`, NLI `0,912`, F1 tipo regras `0,942` × TF-IDF `0,951` × LoRA `0,898` (fases trocadas 10, 14, 33), intenção `1,000` × `0,555`, correção do advogado (3, 98, 9, 1; fonte: 36, 33, 40). Gráficos com matplotlib em SVG (fonte do sistema, cores do tema): `configuracoes.svg` = barras agrupadas por configuração (recusa correta e fonte esperada, em %) com a latência como rótulo; `modelos.svg` = F1 × fases trocadas por modelo de tipo. Seguir a skill de dataviz.
- [ ] **Step 4: ver passar** e abrir os SVGs para olhar.
- [ ] **Step 5: commit.**

### Task 3: Diagramas

**Files:**
- Create: `apresentacao/img/arquitetura.svg`, `apresentacao/img/agentes.svg`, `apresentacao/img/ciclo-mlops.svg`
- Test: `tests/apresentacao/test_diagramas.py`

- [ ] **Step 1: testes** — cada SVG é XML válido, tem `viewBox` e contém os rótulos: arquitetura (`App`, `Backend`, `Redis`, `Worker`, `Postgres`, `MLflow`, `Airflow`, `LLM`) com uma legenda que separa ML de LLM; agentes (`Triagem`, `Pesquisa`, `Análise`, `Comunicação`, `Validação`); ciclo (`avaliar`, `portão`, `aprovação`, `promover`, `smoke`, `rollback`).
- [ ] **Step 2: ver falhar.**
- [ ] **Step 3:** desenhar à mão em SVG, fonte ≥ 18 px no tamanho do slide, cores do tema; ML em `#176b58`, LLM em `#96362e`; setas com o sentido do dado.
- [ ] **Step 4: ver passar**, renderizar o deck e olhar cada diagrama.
- [ ] **Step 5: commit.**

### Task 4: Medições e capturas em produção

**Files:**
- Create: `apresentacao/demo/capturas.py`, `apresentacao/img/cap-*.png`, `apresentacao/custos.md`

**Interfaces:**
- Produces: `apresentacao/custos.md` (tabela com origem de cada valor), as capturas `cap-resposta.png`, `cap-origem.png`, `cap-recusa.png`, `cap-foto-ruim.png`, `cap-airflow.png`, `cap-mlflow.png`, `cap-ci.png`.

- [ ] **Step 1:** custo por pergunta: tokens de entrada e saída das chamadas da pergunta de smoke (log do worker ou `usage` do OpenRouter) × preço do `qwen/qwen3-32b` na página do OpenRouter; VM `Standard_D4as_v4` em eastus (preço da página da Azure, por hora e por mês); comparar AWS `t4g.xlarge` (US$ 0,13/h, `docs/deploy.md`), M4 local e Oracle Always Free. Escrever `custos.md` com fonte e data de cada número.
- [ ] **Step 2:** `capturas.py` (Playwright, Chromium) contra `https://lexai-cbl.eastus.cloudapp.azure.com`: entra como visitante, envia um PDF fictício, faz a pergunta técnica, abre "De onde veio esta resposta", faz um pedido de conselho, envia uma foto ruim; salva as capturas. Airflow e MLflow: captura da execução do `lexai_motor` e da página do `lexai-motor` (credenciais lidas do servidor por SSH, nunca gravadas). CI: captura da execução verde no GitHub.
- [ ] **Step 3:** olhar cada captura; nenhuma com dado pessoal.
- [ ] **Step 4: commit.**

### Task 5: Vídeo da demo e QR

**Files:**
- Create: `apresentacao/demo/gravar.py`, `apresentacao/demo/demo.webm`, `apresentacao/img/demo-capa.png`, `apresentacao/img/qr.svg`

- [ ] **Step 1:** `gravar.py` grava com o `record_video` do Playwright o fluxo da Ana (PDF → resumo com trecho) e da Mariana (pergunta → "De onde veio"), cortando as esperas: grava trechos e junta com `ffmpeg` (binário estático baixado para o scratchpad se não houver no sistema), acelerado para cerca de 90 s.
- [ ] **Step 2:** `demo-capa.png` = um quadro do vídeo; `qr.svg` aponta para o endereço de produção (biblioteca `segno` ou `qrcode`, só para gerar).
- [ ] **Step 3:** teste `test_demo_tem_capa`: o slide 8 tem `<video` com `poster="img/demo-capa.png"`, e os dois arquivos existem.
- [ ] **Step 4:** assistir ao vídeo inteiro. Plano B, se a gravação não ficar boa: as capturas da Task 4 em sequência no slide 8, e o teste aceita imagem no lugar do vídeo.
- [ ] **Step 5: commit.**

### Task 6: Conteúdo dos 17 slides e da reserva

**Files:**
- Modify: `apresentacao/slides.md`

- [ ] **Step 1:** blocos 1, 2 e 3 conforme a tabela do spec: título que diz a conclusão do slide, uma imagem ou uma tabela curta, nota do apresentador com o que falar (3 a 5 frases), a origem dos números e, quando o slide não chega ao nível 3, a frase que diz o que falta. Números só de `NUMEROS` ou de `custos.md`.
- [ ] **Step 2:** reserva (classe `reserva`): recuperação e NLI; LoRA e fine-tuning; LGPD e privacidade; decisões de MLOps; custos detalhados; perguntas prováveis da banca com a resposta curta nas notas.
- [ ] **Step 3:** `uv run pytest tests/apresentacao -q` → PASS; `npm run build`; abrir o HTML e o PDF e ler slide a slide (revisão adversarial: a rubrica ao lado, critério por critério).
- [ ] **Step 4:** ensaio cronometrado lendo só as notas: se passar de 15 min, cortar texto das notas, não slides.
- [ ] **Step 5: commit.**

### Task 7: Entrega

- [ ] **Step 1:** atualizar a #91 (roteiro, prazo 11/12, rubrica, link do Pages) e o cronograma do documento do plano (deck até sex 11/12).
- [ ] **Step 2:** PR da `feat/apresentacao`, CI verde, merge com o ok do Felipe; conferir o workflow do Pages e abrir o link publicado.
- [ ] **Step 3:** entregar ao Felipe o link e o PDF para enviar aos mentores.
