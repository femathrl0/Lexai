# Contribuição da Laysa: glossário na Triagem, pedido do documento, classificador do tipo da pergunta e MCP do DataJud

Quatro peças que fiz no lex_clt.ai e trouxe para o Lexai. **Nada muda no site em produção enquanto ninguém ligar:** cada peça tem a sua variável de ambiente, desligada por padrão. Incluir no deploy, ou não, é decisão do Felipe. Recomendo ligar as três primeiras, pelos motivos de cada seção.

| Peça | Liga com | Onde entra | Custo extra por pergunta |
|---|---|---|---|
| 1. Glossário na Triagem (149 termos) | `LEXAI_GLOSSARIO_TRIAGEM=1` | Triagem (motor A e motor B) | nenhum: responde em ~0,06 ms e pula a busca e a LLM |
| 2. Pedido da foto ou do PDF da decisão | `LEXAI_PEDIR_DOCUMENTO=1` | Triagem (motor A e motor B) | nenhum: mesma coisa |
| 3. Classificador do tipo da pergunta (ML) | `LEXAI_ROTA_PROCESSO=1` | Busca (legada e índice único) | ~0,1 ms (usa o vetor que a busca já calculou) |
| 4. Servidor MCP do DataJud | instalar `mcp` à parte | fora do site | não roda no site |

## 1. Glossário na Triagem

**O que faz.** Quando a pergunta é só a definição de um termo ("O que significa conclusos para despacho?", "oq é preposto?", "Apareceu baixa definitiva, o que significa?"), a Triagem responde com o verbete do glossário, sem busca e sem LLM. A resposta termina dizendo que é uma explicação curta e não substitui um advogado, e oferece explicar como o termo se aplica a uma situação.

**As regras para achar o termo** (`worker/evidencia/glossario.py`):
- o glossário tem 149 termos, cada um com as suas variações (sinônimos, siglas, formas sem acento);
- a pergunta precisa estar inteira num formato de definição: "o que é X", "o que significa X", "X é o quê?", "X?", "me explica X", "quando aparece X, quer dizer o quê?", "o que significa quando aparece X?". Também aceita "no meu processo" no fim;
- se a pergunta vai além do termo ("O que é justa causa e quando posso ser demitido?", "Como faço uma petição inicial?", "Quando sai o trânsito em julgado?"), ela **não** é respondida pelo verbete e segue o fluxo normal;
- a regra só olha perguntas que a guarda de entrada não desviou por risco (escopo, conselho, consulta individual, institucional).

**Arquivos:** `corpus/catalogo/glossario.json` e `worker/evidencia/glossario.py`. No chat aparece o aviso "Glossário" (categoria `definicao`).

## 2. Pedido da foto ou do PDF da decisão do processo

**O que faz.** Hoje, "Saiu a sentença, ganhei?" ou "Recebi uma intimação, o que eu faço?" caem em `consulta_individual` e recebem a recusa genérica. Com a regra ligada, a Triagem reconhece a situação (resultado, recurso, pagamento, prazo, intimação, bloqueio, acordo ou decisão em geral) e responde:
- qual documento precisa ler ("a sentença que o juiz expediu", "o acórdão que o tribunal publicou", "a intimação que você recebeu"…);
- uma explicação geral daquela situação, sem opinar sobre o caso;
- o pedido: "Se você tiver acesso, mande uma foto ou o documento em PDF para que eu analise", com o botão "Enviar documento".

Quando a pessoa manda o documento, a regra que já existia no Lexai entra em ação: a pergunta segue para a Pesquisa sobre os trechos do documento (`pergunta_sobre_documento_enviado`). Pergunta de direito ("Qual o prazo para recorrer de uma sentença?") não pede documento e segue para a busca.

**Arquivos:** `worker/evidencia/decisao_processo.py`. No chat aparece o aviso "Envie o documento" (categoria `documento`). A ação continua `consulta_individual`; o que muda é o sinal `decisao_do_processo` e a resposta.

## 3. Classificador do tipo da pergunta (modelo de ML)

**Problema.** Perguntas sobre o processo ("Quanto tempo o juiz tem para dar o despacho?", "Quantos dias tenho para recorrer?") são respondidas pela parte de processo da CLT (arts. 643 a 910, 625-A a 625-H) e pelo CPC. Na busca geral, decisões e artigos de direito material, que também falam muito de "prazo" e de "juiz", tomam o lugar desses artigos.

**O que faz.** Um classificador diz se a pergunta é sobre o processo. Quando tem confiança alta (probabilidade ≥ 0,51), a busca põe os artigos de processo na frente da legislação, mantendo a ordem do reranker entre eles. Na dúvida, nada muda.

**Modelo.** Embedding BGE-M3 (o mesmo vetor que a busca já calcula) + regressão logística, guardado em JSON (`worker/evidencia/tipo_pergunta_v1.json`): 1.024 pesos, intercepto e limiar. Não é pickle: abrir o arquivo não executa código. O serviço não precisa de scikit-learn; a probabilidade é um produto escalar.

**Como foi escolhido** (`treino/classificador_tipo_pergunta.py`, MLflow, experimento `lexai-tipo-pergunta`). Foram 226 perguntas sintéticas escritas pela equipe, 122 delas processuais, em validação cruzada estratificada 5 × 3. A medida principal é a precisão da rota, porque errar a rota é pior que não rotear.

| Candidato | Acurácia | Precisão | Recall | F1 | AUC | Inferência |
|---|---|---|---|---|---|---|
| Regra de palavras (linha de base) | 0,460 | 0,000 | 0,000 | 0,000 | 0,915 | — |
| TF-IDF + regressão logística | 0,920 | 0,956 | 0,893 | 0,924 | 0,971 | 0,10 ms |
| TF-IDF + SVM linear | 0,916 | 0,956 | 0,885 | 0,919 | 0,972 | 0,10 ms |
| **BGE-M3 + regressão logística (escolhido)** | **0,951** | **0,951** | **0,959** | **0,955** | **0,992** | ~0,1 ms no serviço |
| Híbrido + regressão logística | 0,942 | 0,958 | 0,934 | 0,946 | 0,990 | 0,12 ms |
| Híbrido + XGBoost | 0,916 | 0,964 | 0,877 | 0,918 | 0,986 | 0,16 ms |

**Efeito na busca, medido no lex_clt.ai** (82 perguntas processuais, `avaliacao/resultados/tipo_pergunta/busca.json`):

| Medida | Sem a rota | Com a rota |
|---|---|---|
| Acerto@1 | 0,439 | 0,476 |
| Acerto@3 | 0,646 | 0,671 |
| MRR | 0,544 | 0,565 |
| nDCG@3 | 0,565 | 0,591 |
| Artigos de processo no top 3 | 89,4% | 97,2% |

81 das 82 perguntas foram roteadas; 5 melhoraram e nenhuma piorou.

**Limites.**
- Em 26 das 82 perguntas o artigo certo nem chega aos candidatos. Ali a rota não ajuda: reordenar não traz o que não foi buscado.
- As perguntas são sintéticas.
- Os números são do índice do lex_clt.ai. No índice único do Lexai (`corpus_juridico`) a rota foi ligada e testada (a `referencia` "CLT, Art. 818" é reconhecida), mas o ganho ainda não foi medido aqui.

**Arquivos:**
- `worker/evidencia/tipo_pergunta.py` e o modelo `worker/evidencia/tipo_pergunta_v1.json`;
- a rota em `worker/evidencia/recuperador.py` e `worker/evidencia/corpus_unico.py`;
- dados em `avaliacao/dados/classificador/` e resultados em `avaliacao/resultados/tipo_pergunta/`;
- o script de treino `treino/classificador_tipo_pergunta.py`. Não confundir com `treino/classificador_tipo.py`, que classifica o tipo do documento.

O diagnóstico da busca ganha o campo `tipo_pergunta` (tipo, probabilidade, versão) para acompanhar a rota.

Para retreinar:

```bash
uv run python -m treino.classificador_tipo_pergunta --vetores vetores.npy --gerar-vetores --exportar
```

O script usa scikit-learn e scipy (grupo de treino). O XGBoost é opcional: só o candidato híbrido precisa dele.

## 4. Servidor MCP do DataJud

Ferramentas de leitura da API Pública do CNJ: `buscar_processo`, `pesquisar_processos` e `listar_tribunais`. Ficam fora do site; servem para a equipe conferir processos (por exemplo, se o número citado numa decisão existe e em que fase está). Instalação e limites estão em [docs/datajud_mcp.md](../datajud_mcp.md).

Se um dia entrar no site, a regra é consultar só pelo número CNJ completo e válido, nunca por nome ou CPF.

## O que esperar nas métricas (e o que ainda não foi medido)

- **Tempo de inferência.** Hoje a pergunta passa pela busca, pela LLM e pelo verificador. Perguntas de definição e perguntas sobre a decisão do próprio processo passam a ser respondidas na Triagem, em menos de 1 ms e sem gastar tokens do Groq. Isso também alivia a cota diária de tokens para as outras perguntas. A latência média só cai na proporção dessas perguntas no tráfego real, que ainda não foi contada no Lexai.
- **Busca.** Nas perguntas de processo, a rota do classificador põe os artigos certos mais acima (números da seção 3). Para confirmar no índice do Lexai, basta rodar a avaliação da busca com e sem `LEXAI_ROTA_PROCESSO=1`.
- **Verificação.** As respostas do glossário e do pedido de documento são textos fixos, revisados e sem LLM. Não criam frases sem fonte, e o verificador nem é chamado. A rota de processo entrega à LLM os artigos que sustentam a resposta, o que deve reduzir frases sem sustentação nessas perguntas. Isso ainda não foi medido.
- **Recusa.** A recusa de conselho e de previsão não muda: conselho ("devo recorrer?") continua desviado. O que muda é a pergunta sobre a decisão do próprio processo: em vez da recusa genérica, recebe uma explicação útil e o caminho para mandar o documento.

## Como ligar

```bash
LEXAI_GLOSSARIO_TRIAGEM=1
LEXAI_PEDIR_DOCUMENTO=1
LEXAI_ROTA_PROCESSO=1
```

As três vão nas variáveis do worker (o `.env` do Compose ou o painel da hospedagem). Desligar é apagar a variável, ou deixar diferente de `1`.

## Testes

- `tests/agentes/test_triagem_glossario_documento.py`: definições reconhecidas e não reconhecidas, situações do processo, perguntas de direito que seguem para a busca, e que nada muda com as variáveis desligadas.
- `tests/worker/test_tipo_pergunta.py`: artigos de processo (busca legada e índice único), a variável da rota, a reordenação e o modelo exportado.
- `tests/worker/test_datajud.py`: cliente do DataJud, sem rede.
