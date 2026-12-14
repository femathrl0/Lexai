# Apresentação: métricas, testes e uso de IA — plano

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** deck e roteiro cobrindo métricas, testes e o porquê/como da IA, com números reais.

**Architecture:** só conteúdo: `apresentacao/slides.md` (Marp) e `apresentacao/roteiro.md`; o teste do deck
(`tests/apresentacao/test_slides.py`) é o portão.

**Tech Stack:** Marp, pytest.

**Spec:** `docs/superpowers/specs/2026-12-14-apresentacao-metricas-testes-ia-design.md`

## Global Constraints

- 17 slides principais; ≤ 40 palavras fora de tabela; tabelas ≤ 7 linhas de corpo; nota em todo slide.
- Todo número com a origem na nota (arquivo do repositório).
- João (1–3) e Mayara (7, 8, 17) sem números para defender; slides novos com Laysa e Felipe.
- Tempo total da fala ≤ 12:30 (folga para 15 min).

## Números e origens (fixos)

| Número | Origem |
|---|---|
| 1.120 testes: 600 do sistema atual (worker 155, treino 95, avaliação 82, backend 65, modelos 50, apresentação 50, agentes 49, contratos 22, orquestração 22, integração 6, infra 2, raiz 2) + 520 do motor v3.6 (`tests/legado`) | `uv run pytest --collect-only -q` |
| Portões do CI: ambiente travado, contratos, esquema Pandera, teste congelado, acervo, regressão de modelo e erro grave, privacidade/SSE com Postgres, fidelidade com respostas gravadas; DAGs; build do frontend | `.github/workflows/ci.yml` |
| Tipo/fase regras F1 0,942 (10 fases trocadas); TF-IDF 0,951 (14); LoRA 0,898 (33) | `treino/relatorios/final.md`, `lora_tipo.md` |
| Resultado do pedido F1 0,982 (1 troca grave) | `treino/relatorios/final.md` |
| Intenção F1 1,000 (35 reais, 0 grave); 0,908 (140 rascunho, 1 grave); TF-IDF 0,555 | `treino/relatorios/intencao.json` |
| Campos: acerto 0,985 · 0,966 · 0,820; inventado 0,7% · 2,1% · 3,5% | `treino/relatorios/final.md` |
| Busca de leis nDCG@5 0,959 dev / 0,956 teste, Recall@3 1,00; mMiniLM 0,903, denso 0,877, híbrido sem reranker 0,826 | `decisoes/0016`, `benchmark_rerankers.md` |
| Jurisprudência MRR@10 0,86, Hit@3 0,875 (16 perguntas) | `avaliacao/resultados/metricas_finais_ia.md` |
| NLI P = R = 0,912 (105 pares-ouro; 6 liberadas falsas, 6 barradas boas) | `benchmark_nli.md`, `decisoes/0020` |
| Juiz LLM 27B 0/25; regras 10/25 contra o advogado | `decisoes/0020` |
| Flesch PT 61,4; 33/33 frases com trecho; 15/15 recusas; 102,6 s/pergunta | `metricas_finais_ia.md` |
| Foto ruim P = R 1,00; CER 0,024; ruído 2% → 0,92 para 0,70 | `relatorio-final.md` §7 |

## Review Focus

- Slide com texto demais ou tabela com mais de 7 linhas: `test_texto_curto`, `test_tabelas_curtas`.
- Número no deck sem origem ou divergente do repositório: conferir pela tabela acima.
- Numeração de slides citada no roteiro e nas notas ("slide 11", "slide 14 responde ao slide 3") desatualizada.
- Passagens entre quem fala quebradas pela nova ordem.
- Tempo passando de 12:30.

---

### Task 1: Deck

**Files:** Modify `apresentacao/slides.md`. Test: `tests/apresentacao/test_slides.py` (sem mudança).

- [ ] Slide 6 novo "Onde usamos IA e por quê" (Laysa): tabela tarefa | como | por quê | métrica, 6 linhas
  (conselho, tipo/fase/pedido, foto, busca, verificação, redação).
- [ ] Mover Demo e Quando dá errado para 7 e 8 (notas iguais, horários novos).
- [ ] Fundir Produção e Custos num slide 10 (Felipe).
- [ ] Slide 11 novo "Como testamos" (Felipe): destaque 1.120 testes, tabela de portões.
- [ ] Slide 15 Modelos: tabela completa (7 linhas); gráfico `modelos.svg` vai para a reserva.
- [ ] Slide 16: acrescentar a meta-avaliação (juiz LLM 0/25, regras 10/25, NLI 0,912).
- [ ] Decisões vira reserva; reservas novas: testes por área, escolha da LLM, classificadores (gráfico), perguntas sobre métricas e testes.
- [ ] Atualizar horários e passagens em todas as notas.
- [ ] Rodar `uv run pytest -q tests/apresentacao` → todos passam.
- [ ] Commit.

### Task 2: Roteiro

**Files:** Modify `apresentacao/roteiro.md`.

- [ ] Tabela de quem fala, tempos e passagens com a nova numeração.
- [ ] Renumerar referências a slides em todas as seções.
- [ ] Seção nova de estudo técnico "Métricas, testes e IA" com o porquê de cada métrica, como cada modelo foi
  testado, por que LLM só na redação e por que o juiz LLM não decide; perguntas prováveis com respostas curtas.
- [ ] `grep -n "slide [0-9]" apresentacao/roteiro.md` e conferir cada referência.
- [ ] Commit; push na branch do PR #170.
