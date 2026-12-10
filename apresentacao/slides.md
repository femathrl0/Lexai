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
Residência em IA · Desafio 2 · UnB · 15/12/2026

<!--
Bloco 1. Abrir com a Ana: ela recebeu uma sentença e não sabe se ganhou ou perdeu.
-->

---

# O problema: a Ana recebeu uma sentença e não entendeu

<!--
Origem: docs/relatorio-final.md, seção 2.
-->

---

# A proposta e como medimos sucesso

<!--
Origem: docs/relatorio-final.md, seções 1, 2 e 10; docs/manual.md (meta zero de erro grave).
-->

---

# Por que LLM, e onde não usamos LLM

<!--
Origem: avaliacao/configuracoes/relatorio_semana3.md; docs/relatorio-final.md, seção 5.
-->

---

# Arquitetura

<!--
Origem: docs/relatorio-final.md, seção 3.
-->

---

# Uma pergunta, cinco agentes

<!--
Origem: docs/decisoes/0002; worker/evidencia/agentes/.
-->

---

# Decisões e alternativas

<!--
Bloco 2. Origem: docs/decisoes/.
-->

---

# Demo: o Lexai em produção

<!--
Origem: gravado em produção (Azure).
-->

---

# Quando dá errado

<!--
Origem: capturas em produção.
-->

---

# Produção e automação

<!--
Origem: infra/docker-compose.prod.yml; .github/workflows/; infra/scripts/deploy.sh.
-->

---

# Custo e construir × comprar

<!--
Origem: apresentacao/custos.md.
-->

---

# Monitoramento e drift

<!--
Bloco 3. Origem: orquestracao/dags/lexai_monitoramento.py; treino/deriva.py.
-->

---

# Ciclo de vida do modelo

<!--
Origem: orquestracao/dags/lexai_motor.py; execução de 10/12 no servidor.
-->

---

# Resultados contra o baseline

<!--
Origem: avaliacao/configuracoes/relatorio_semana3.md.
-->

---

# Modelos e componentes

<!--
Origem: treino/relatorios/final.md; benchmark_nli.md; benchmark_rerankers.md.
-->

---

# Análise de erros e limitações

<!--
Origem: docs/relatorio-final.md, seções 6 e 11.
-->

---

<!-- _class: lead -->

# Obrigado

<!--
Fechamento: o que aprendemos em uma frase; abrir para perguntas.
-->
