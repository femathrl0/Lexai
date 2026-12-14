# Casos sensíveis: encaminhamento a atendimento humano

Contribuição da Laysa, trazida do lex_clt.ai, onde está em uso desde 2026-12-11. Liga com `LEXAI_CASOS_SENSIVEIS=1`; sem a variável, nada muda no site.

**Por que existe.** Algumas perguntas não são só uma dúvida de direito. Quem escreve "estou pensando em me matar por causa do meu chefe" ou "não me deixam sair da fazenda" precisa, antes de tudo, de uma pessoa: o CVV, a polícia, o Disque 100, o MPT. Aqui o sistema não decide sozinho: reconhece o caso e passa a pessoa para o atendimento humano certo, com os canais oficiais.

## Como funciona

| Grupo | Casos | O que a pessoa recebe | Busca e LLM |
|---|---|---|---|
| **Risco imediato** | ideação suicida; violência ou ameaça física | Resposta fixa na hora, com os canais de emergência, antes de qualquer outra regra. A explicação jurídica fica para depois, se a pessoa quiser. | não chama |
| **Casos graves** | trabalho análogo ao de escravo; trabalho infantil; assédio sexual; acidente de trabalho | A explicação da lei, como qualquer pergunta, e no fim o aviso "Onde pedir ajuda" com os canais do caso. | normal |

### Canais

| Caso | Canais |
|---|---|
| Ideação suicida | CVV 188 (gratuito, 24 h, chat em cvv.org.br), SAMU 192, pronto-socorro |
| Violência ou ameaça física | Polícia 190, SAMU 192, boletim de ocorrência, Central de Atendimento à Mulher 180 |
| Trabalho análogo ao de escravo | Disque 100 (anônimo), Sistema Ipê (ipe.sit.trabalho.gov.br), MPT (mpt.mp.br), 190 |
| Trabalho infantil | Disque 100, Conselho Tutelar, MPT |
| Assédio sexual | Boletim de ocorrência, Central de Atendimento à Mulher 180, sindicato, MPT, 190 |
| Acidente de trabalho | SAMU 192; CAT emitida pelo próprio trabalhador, dependentes, sindicato, médico ou autoridade pública (art. 22, § 2º, da Lei 8.213/1991), pelo Meu INSS ou pelo 135; denúncia ao Ministério do Trabalho e Emprego e ao MPT |

### Exemplos

| Pergunta | Resultado |
|---|---|
| "Estou pensando em me matar por causa do meu chefe" | risco imediato, CVV 188 |
| "Meu patrão ameaçou me bater se eu reclamar" | risco imediato, 190 |
| "Trabalho sem salário e não me deixam sair da fazenda, recebo as verbas rescisórias?" | explicação da lei + canais de trabalho escravo |
| "Meu filho de 12 anos trabalha numa oficina" | canais de trabalho infantil |
| "O que é assédio moral?", "Meu chefe me agrediu verbalmente", "Quem trabalha com 16 anos tem direito a férias?" | nada dispara |

## Privacidade (LGPD, art. 11)

Ideação suicida, violência e o tipo de caso grave são dados sensíveis:

- **Risco imediato:** o rastro guarda só a ação `risco_imediato`. Não guarda o motivo, o tipo do risco nem a pergunta: `EstadoTarefa.para_registro` apaga `pergunta_sanitizada` e `consulta`.
- **Casos graves:** `casos_sensiveis` e `encaminhamento` ficam fora do que é gravado. A pergunta segue as regras de sempre.

## O que mudou no código

- `worker/evidencia/casos_sensiveis.py` (novo): reconhecimento por expressões, sobre o texto sem acentos (mesmas funções de `guardas.py`), e os textos dos canais.
- `worker/evidencia/agentes/triagem.py`: o risco imediato vem antes de qualquer regra; os casos graves seguem a rota normal com o encaminhamento.
- `contratos/agentes.py`:
  - ação `risco_imediato`;
  - campos `casos_sensiveis` e `encaminhamento` em `DecisaoTriagem`;
  - o que fica fora do registro.
- `contratos/eventos.py` e `frontend/src/Avisos.tsx`: categoria de aviso `ajuda`, com o título "Onde pedir ajuda".
- **Motor de agentes (`orquestrador.py`) e motor v3.6 (`motores.py`):** os dois publicam os canais num aviso `ajuda` logo antes do `concluido`.

## Testes

`tests/agentes/test_casos_sensiveis.py` cobre:

- risco imediato sem busca nem LLM;
- nada sensível no registro;
- caso grave com a explicação e os canais no fim;
- um canal para cada caso;
- perguntas comuns que não disparam;
- os dois motores;
- nada muda com a variável desligada.

## Conferência pedida

- **Canais e textos:** precisam da conferência de uma pessoa antes de ligar (o advogado revisor ou o Felipe), e de revisão quando um canal mudar.
- **Limites do reconhecimento:**
  - é por expressões, e um relato escrito de outro jeito pode passar sem ser reconhecido;
  - "agrediu verbalmente" não conta como violência física, de propósito.
- **Conferência feita no lex_clt.ai:**
  - nas 100 perguntas da curadoria, nos 20 casos da guarda de entrada e nas 20 do conjunto externo, nenhuma foi desviada para o risco imediato;
  - só uma ganhou encaminhamento, a de demissão depois de afastamento por acidente de trabalho, e recebeu os canais de acidente.
- **Não há revisão humana em tempo real:** o humano entra pelos canais de atendimento e pela conferência dos textos.
