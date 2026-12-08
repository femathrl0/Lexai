# Datasheet do acervo — Lexai

Atualizado em 08/12/2026 para a issue #36. Estado: documentação técnica para revisão do grupo; não constitui aprovação da Curadoria.

## Motivação e escopo

O acervo apoia a recuperação de legislação e jurisprudência e os testes de leitura, classificação e explicação de documentos trabalhistas. O Lexai explica o conteúdo e suas fontes; não substitui orientação profissional. Documentos enviados por pessoas usuárias não integram automaticamente o acervo de treino ou avaliação.

Este datasheet distingue os arquivos efetivamente presentes neste checkout dos acervos e experimentos descritos em relatórios históricos. A evidência reproduzível é [`evidencias/acervo.json`](evidencias/acervo.json), produzida por [`avaliacao/auditar_acervo.py`](../avaliacao/auditar_acervo.py). O [relatório de dados](relatorio_dados.md) discute os resultados e as pendências.

## Composição observada

| Conjunto disponível | Unidade | Quantidade | Evidência |
|---|---|---:|---|
| Legislação estruturada | Artigo | 5.284, em 25 normas distintas | `dados/processed/legislacao/legislacao_artigos_completos.json` |
| Estratégia A | Chunk por artigo | 5.284 | `dados/chunks/legislacao/chunks_A_artigo.json` |
| Estratégia D | Chunk de parágrafo completo | 10.971 | `dados/chunks/legislacao/chunks_D_paragrafo_completo.json` |
| Jurisprudência da demo | Documento | 505 documentos (302 súmulas e 203 ementas) | `corpus/jurisprudencia/recorte_demo.jsonl` |
| Documentos fictícios multimodais | Texto de documento | 4: três sentenças e um recurso ordinário | `avaliacao/multimodal/documentos/` |
| Verificador NLI | Par frase/trecho | 105 | `avaliacao/pares_ouro/verificador_v1.jsonl` |
| Demo dos agentes | Pergunta | 15 | `avaliacao/agentes/perguntas_demo.jsonl` |
| Guarda de intenção | Caso por molde | 486 | `avaliacao/dados/intencao/casos_v1.jsonl` |
| Legislação: desenvolvimento | Pergunta | 11 | `avaliacao/dados/legislacao/eval_dataset_dev_aprovado.json` |
| Legislação: teste reservado | Pergunta | 9 | `avaliacao/dados/legislacao/eval_dataset_test_aprovado.json` |
| Referências da avaliação de legislação | Referência | 18 | `avaliacao/dados/legislacao/referencias_aprovadas.json` |

As estratégias A e D são representações da mesma legislação: suas quantidades não devem ser somadas como documentos independentes. As 18 referências também não são 18 perguntas. Não há ids ausentes ou duplicados nos dez conjuntos estruturados examinados; isso não prova ausência de duplicatas semânticas.

O recorte da demo não disponibiliza uma chave de processo ou vara para refazer essas contagens; 203 ementas não devem ser apresentadas como 203 processos distintos. Sem o lote bruto de documentos processuais, não há distribuição observada por vara do TRT-10 a declarar.

A atualização EC 141/2026 e as notas do divisor da LC 150 ficam separadas em `corpus/atualizacoes_legislacao/`. A declaração de 26 normas no manifesto inclui essa atualização; a base estruturada acima continua contendo 25. Não se deve trocar uma contagem pela outra.

## Fontes, coleta e licenças declaradas

| Fonte | Proveniência registrada | Condição documentada |
|---|---|---|
| LawCodex/br | Commit `e2a0e14bfc5cddf9a88b2aa05c66536cdb547aa1`; obtenção declarada em 04/11/2026 | Revisão das condições de reutilização pendente em `corpus/README_lawcodex.md` |
| Súmulas do recorte da demo | Livro oficial do TST, edição de julho de 2018; hash da fonte em `corpus/jurisprudencia/relatorio_recorte.json` | O projeto o descreve como texto oficial; não representa atualização jurídica posterior a essa edição |
| Ementas do recorte da demo | RepoJus, TRT-10/2024, revisão `91aa953b3c976a8688135dea49cf6644f7732243` | CC BY 4.0 declarada no relatório de origem; manter atribuição e proveniência |
| Documentos multimodais | Quatro textos fictícios e seus gabaritos no repositório | Material de teste; nomes e identificadores deliberados não representam consentimento para usar dados reais |

Essas condições são transcritas do [manifesto](../corpus/manifesto.yml) e da [documentação do recorte](../corpus/jurisprudencia/README.md), sem nova verificação jurídica externa nesta entrega. A base reduzida de jurisprudência e o índice de precedentes maiores citados no manifesto são inventário declarado; não foram baixados, reindexados nem recontados aqui. O acervo específico de documentos processuais públicos do TRT-10 continua indicado como “a coletar”.

## Anonimização e verificação

Há mecanismos diferentes, com escopos próprios:

1. O recorte de ementas exclui cabeçalhos, descarta indícios de nomes, empresas e saúde e mascara identificadores. As regras e contagens históricas estão em `worker/ingestao/jurisprudencia/recorte_demo.py` e `corpus/jurisprudencia/relatorio_recorte.json`.
2. O helper `worker/leitura/anonimizador.py` mascara CPF, CNPJ, e-mail, telefone, CEP, OAB, RG, contas, nomes após alguns rótulos e alguns padrões de saúde. Suas contagens não guardam os valores encontrados.
3. O fluxo de trechos do documento usa `worker/leitura/extracao.py`, que coleta nomes rotulados e aplica máscaras ao texto. Não é o mesmo algoritmo do helper anterior. Nenhum deles identifica de forma geral todo nome, endereço ou dado clínico em texto livre.
4. A auditoria desta entrega procura cinco formatos explícitos nos campos textuais declarados: CPF, CNPJ, e-mail, número CNJ e telefone com DDD entre parênteses. Exporta apenas contagens. Conjuntos cujos textos não foram examinados recebem `sinais_identificadores: null`.

No recorte de 505 documentos, não houve ocorrência desses cinco formatos nos campos examinados; `fonte` e `versao` estão presentes em todos os registros. Isso é evidência de uma checagem limitada, não certificado de anonimização.

## Primeiro lote de PDFs e precedentes (#8)

O lote disponível contém quatro PDFs sintéticos gerados de textos versionados. O teste [do lote](../tests/worker/test_lote_sintetico.py) recria cada arquivo em pasta temporária, lê os blocos com o leitor nativo e confirma a presença dos oito nomes esperados e dos quatro números de processo antes do mascaramento. Depois, verifica a ausência desses nomes, dos demais nomes rotulados e dos cinco padrões de identificadores em duas saídas, a do anonimizador e a do mascaramento de documento. Os quatro PDFs passaram. O teste usa o gabarito só para conferir os resultados. Não houve coleta de autos reais, OCR de fotos ou validação humana neste lote.

Na [divisão de precedentes](../worker/ingestao/precedentes/chunking.py), só registros buscáveis entram no índice. Uma súmula ou orientação jurisprudencial (OJ) com pelo menos dois itens gera um trecho por item com o preâmbulo repetido. Sem a divisão, entra o enunciado inteiro. O cabeçalho conserva citação, título e item. O limite de 220 tokens orienta a quebra por frases, mantendo inteira uma frase que exceda o limite. Na recuperação, o item aponta para o registro completo. O recorte local da demo é separado desse índice e contém súmulas e ementas, sem OJs. A Curadoria retirou 29 súmulas canceladas, 2 suspensas e 16 em quarentena no [PR #140](https://github.com/femathrl0/Lexai/pull/140).

## Protocolo de anonimização dos lotes (#1)

1. Manter originais e mapeamentos em área restrita fora do Git. Registrar fonte, versão, autorização de uso e quantidade de documentos. Agrupar por processo antes de separar treino, validação e teste.
2. Ler o documento inteiro antes de dividir o texto. Identificar partes, empregador, testemunhas, representantes e assinaturas pelos rótulos e mascarar as repetições no corpo. Substituir CPF, CNPJ, processo, contatos, endereço rotulado e sinais de saúde. Não publicar o original com uma camada de texto mascarada por cima.
3. Revisar visualmente cabeçalhos, rodapés, assinaturas, imagens, metadados e trechos livres. Procurar também nomes abreviados, endereço sem rótulo, diagnósticos narrativos e combinações que identifiquem uma pessoa. Se houver resíduo ou dúvida, separar o documento e revisar antes de liberar o lote.
4. Registrar por lote a versão das regras, quantidades de entrada, descartes, substituições por categoria, resíduos, responsável pela revisão e decisão. Guardar apenas totais na evidência pública. Excluir textos originais, valores detectados e chaves de associação dos logs e relatórios.
5. Repetir a varredura após qualquer correção, conferir amostras e validar o esquema e a separação por processo. A revisão humana permanece pendente para dados reais. As [contagens do ensaio](evidencias/acervo.json) medem apenas os padrões e o gabarito disponíveis.

Os textos de teste incluem identificadores deliberados. A auditoria encontrou um CPF formatado nas perguntas da demo e 17 ocorrências de formato CNJ nos casos de intenção. Há ainda quatro ocorrências de formato CNJ no texto da CLT e nas duas representações de chunks correspondentes. Um padrão reconhecido não determina sozinho a origem ou o caráter pessoal do dado; não se somam essas representações como casos independentes. Os valores não são reproduzidos no relatório.

## Anotação e aprovação

Os 105 pares NLI estão marcados no próprio arquivo como rascunho aguardando aceite da Curadoria: 68 `sustenta`, 24 `contradiz` e 13 `nao_trata`. Os 486 casos de intenção também aguardam aceite. O nome de diretório `pares_ouro` não transforma esses rótulos em validação humana concluída.

O gabarito dos quatro documentos fictícios foi escrito junto com os textos; sua nota declara revisão da Curadoria pendente. Entrevistas, dupla anotação, kappa de Cohen e Label Studio em operação foram cortados pela [decisão 0015](decisoes/0015-equipe-de-tres.md). Não há kappa humano medido a declarar. Um teste unitário da fórmula de kappa não é evidência de concordância entre anotadores.

## Divisões e congelamento

O teste de recuperação da legislação tem nove perguntas reservadas e hash `7d094eddf4d34e7e3ce0cc39045b425630170b501b20a8a29ed236500b5e8b74`. O marcador registra congelamento em `2026-11-05T04:41:00.396102+00:00`. `treino.teste_congelado.verificar` confirmou que o conteúdo atual continua correspondendo a esse hash. As 11 perguntas de desenvolvimento são separadas desse teste.

Para os experimentos com documentos do RepoJus, `treino/classificador_tipo.py` define uma atribuição por hash do número do processo, com semente `lexai-divisao-v1` em `params.yaml` e faixas 70/15/15. Isso evita que documentos do mesmo processo sejam atribuídos a divisões diferentes pela função. O lote bruto não está disponível neste checkout, portanto a auditoria não recompôs as contagens das divisões nem comprovou a composição histórica de treino/teste. O helper genérico `dividir_por_processo`, em `worker/leitura/anonimizador.py`, é outro procedimento e não deve ser usado para refazer silenciosamente um experimento já congelado.

## Lotes e modalidades disponíveis

No momento da auditoria não havia Parquet em `dados/raw/`. O relatório histórico `treino/relatorios/esquemas.json` registra um lote RepoJus de 23.770 linhas validado em outra execução; esse registro não equivale a uma nova validação nesta máquina.

O roteiro #88 planeja 20 fotografias, mas há zero fotos declaradas como capturadas e zero arquivos de foto presentes. Os quatro PDFs de impressão foram gerados a partir dos textos fictícios; não são capturas de celular. CER, comparação entre leitores, recusa de fotos reais e seleção de três imagens para demo continuam pendentes. Os relatórios sintéticos em `avaliacao/multimodal/resultados/` não substituem essa coleta.

## Versionamento e reprodução

A legislação estruturada e seus chunks entram diretamente no Git pela [decisão 0006](decisoes/0006-base-de-legislacao-no-git.md), com preservação de bytes em `.gitattributes`. O manifesto mantém a revisão de origem. A evidência desta entrega contém SHA-256 dos arquivos e do JSON canônico, contagens, cobertura dos campos de rastreio e estado do teste reservado.

`raw/`, `interim/` e `output/` ficam fora do Git. Embora exista uma configuração de remoto DVC, não foram encontrados ponteiros `dados/*.dvc` neste checkout e o acesso ao remoto não foi testado. Não se declara que os documentos processuais estejam reproduzíveis via `dvc pull`.

```bash
uv run python -m avaliacao.auditar_acervo --conferir
uv run python -m treino.teste_congelado
```

Para atualizar a evidência após uma mudança deliberada do acervo: `uv run python -m avaliacao.auditar_acervo`, seguido da revisão deste datasheet e do relatório. O modo `--conferir` não regrava arquivos e compara os dados versionados, ignorando diferenças locais de captura e de configuração DVC. Não altera perguntas reservadas nem seus hashes.

## Vieses, usos e limites

- O recorte de jurisprudência é restrito ao TRT-10, ao ano de 2024 e aos temas selecionados para a demo; não representa todos os tribunais, classes ou resultados possíveis.
- Os quatro sintéticos cobrem poucos formatos e não sustentam alegações de desempenho em fotos reais, varas diferentes ou documentos de saúde.
- Rótulos por regras, metadados ou geração assistida permanecem prata enquanto a revisão humana não estiver concluída. Classes raras e erros de rotulagem podem distorcer resultados.
- O livro de súmulas é histórico e há ressalvas de vigência nos precedentes. Não usar o acervo como garantia de entendimento jurídico atual.
- Não usar as bases para reidentificação, decisão automatizada sobre direitos, aconselhamento individual ou cálculo de chances de êxito. Não reutilizar documentos de usuários como treino sem autorização e revisão próprias.
- Consentimento, retenção e exclusão dos uploads seguem a [decisão 0017](decisoes/0017-sessoes-e-privacidade.md); isso não substitui o controle de publicação do acervo.
