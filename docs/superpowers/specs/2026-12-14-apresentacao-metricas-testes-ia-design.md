# Apresentação: métricas, testes e uso de IA (design curto)

Data: 14/12/2026 · banca em 15/12.

**Por quê.** Os mentores vão focar as perguntas em métricas, testes (avaliação dos modelos e testes de software) e em
por que e como a LLM e a IA em geral foram usadas. O deck mostra pouco disso: 3 modelos, nenhum teste, nenhum mapa
de onde entra a IA.

**Objetivo.** Cobrir os três temas na apresentação (15 min) e nas perguntas (reserva e roteiro), com o máximo de
números reais do repositório e a origem de cada um.

**Restrições.** 17 slides principais, até 40 palavras fora de tabela e tabelas de até 7 linhas
(`tests/apresentacao/test_slides.py`); João e Mayara seguem com as partes sem defesa técnica; os slides novos ficam
com Laysa e Felipe; nenhum número sem origem no repositório.

**Abordagens.**
- **A (escolhida): trocar e fundir.** Slide novo "onde usamos IA e por quê" (Laysa, após os agentes); produção e
  custos num slide só; slide novo "como testamos" (Felipe); decisões vão para a reserva; modelos com a tabela
  completa; "onde erramos" com a meta-avaliação (juiz LLM × advogado); reserva nova.
- B: deck quase igual e reserva pesada. Descartada: a banca não veria testes nem o mapa da IA na fala.
- C: reestruturar em torno de métricas. Descartada: reescreve tudo na véspera e muda falas já ensaiadas.

**Deck novo (17).** 1–3 João · 4 LLM sozinha, 5 agentes, 6 **onde usamos IA** (Laysa) · 7 demo, 8 quando dá errado
(Mayara) · 9 arquitetura, 10 **produção e custo**, 11 **como testamos**, 12 ciclo de vida, 13 monitoramento (Felipe) ·
14 resultados, 15 **modelos (tabela completa)**, 16 **onde erramos + quem avalia o avaliador** (Laysa) · 17 Mayara.

**Reserva nova.** Testes por área; escolha da LLM (decisão 0016); decisões (o antigo slide 9); comparação dos
classificadores (gráfico `modelos.svg`); perguntas prováveis sobre métricas e testes.

**Roteiro.** Tabela de quem fala, tempos e passagens; estudo técnico e perguntas prováveis de métricas, testes e IA
(por que cada métrica, como cada modelo foi testado, por que LLM só na redação, por que o juiz LLM não decide).

**Fica para quem faz.** Redação das notas dentro do limite de tempo; quais números vão para a reserva quando não
couberem no principal.
