# Relatório de dados — acervo, anonimização e lotes

Entrega técnica da issue #43 · 07/12/2026 · revisão do grupo e da Curadoria pendentes.

## Resultado da entrega

O checkout contém a base de legislação estruturada, duas representações de chunks, um recorte de jurisprudência da demo, conjuntos de avaliação e quatro documentos fictícios. O [datasheet](datasheet.md) documenta finalidade, composição, coleta, anotação, divisões, usos e limitações. A [auditoria agregada](evidencias/acervo.json) fornece contagens e hashes reproduzíveis, sem copiar textos, perguntas, ids de registros ou correspondências de dados pessoais.

Não foram coletados novos documentos públicos, tiradas fotos de celular, refeitas anotações humanas ou executados treinos nesta entrega. As quantidades abaixo foram medidas nos arquivos disponíveis; resultados de execuções anteriores são identificados como históricos.

## Método e rastreabilidade

`avaliacao/auditar_acervo.py` lê dez conjuntos estruturados e o gabarito dos quatro sintéticos. Verifica disponibilidade, ids ausentes/duplicados, distribuições com rótulos controlados, campos de origem e padrões explícitos de identificadores nos campos textuais selecionados. Também recalcula o hash do teste reservado de legislação e faz um ensaio separado do helper de anonimização nos sintéticos.

O JSON registra SHA-256 dos bytes observados e do conteúdo JSON canônico. A comparação automática usa o conteúdo canônico para não confundir diferenças de fim de linha com mudança dos registros. O estado de fotos locais, lotes brutos e configuração DVC fica separado dos dados versionados. O programa não baixa arquivos, abre modelos, altera o acervo ou acessa o remoto DVC.

## Acervo disponível

| Família | Medição atual | Interpretação |
|---|---|---|
| Legislação | 5.284 artigos em 25 normas; 5.284 chunks A e 10.971 chunks D | Duas representações do mesmo corpus, não novos documentos |
| Jurisprudência da demo | 349 súmulas e 203 ementas, total 552 | Recorte limitado; todos têm `fonte` e `versao` |
| Sintéticos multimodais | Três sentenças e um recurso ordinário | Material fictício para leitura e regressão; não prova generalização |
| Avaliação NLI | 105 pares: 68 sustentam, 24 contradizem e 13 não tratam | Todos ainda marcados como rascunho/pendentes |
| Intenção | 486 casos por molde | 144 responder, 108 orientar sem aconselhar, 90 consulta individual, 48 fora do escopo, 90 outra jurisdição e 6 institucionais |
| Demo dos agentes | 15 perguntas | Inclui casos informativos, negativos e armadilhas |
| Recuperação da legislação | 11 perguntas de desenvolvimento, 9 de teste e 18 referências | O hash do teste reservado confere com o marcador congelado |

Nos dez conjuntos examinados, não houve id ausente ou duplicado. Na legislação e nos chunks, não faltam os campos de origem exigidos pela auditoria. Isso não substitui a validação completa de esquema, a deduplicação semântica nem a aprovação do conteúdo.

## Anonimização: resultado e limitações

### Checagem de padrões nos arquivos disponíveis

| Campos examinados | Ocorrências de CPF formatado | Ocorrências de formato CNJ | Demais padrões examinados |
|---|---:|---:|---|
| Texto dos artigos de legislação | 0 | 4 | CNPJ, e-mail e telefone formatados: 0 |
| Texto dos chunks A | 0 | 4 | CNPJ, e-mail e telefone formatados: 0 |
| Texto dos chunks D | 0 | 4 | CNPJ, e-mail e telefone formatados: 0 |
| Texto do recorte de jurisprudência | 0 | 0 | CNPJ, e-mail e telefone formatados: 0 |
| Frase e trecho dos pares NLI | 0 | 0 | CNPJ, e-mail e telefone formatados: 0 |
| Perguntas da demo | 1 | 0 | CNPJ, e-mail e telefone formatados: 0 |
| Perguntas dos casos de intenção | 0 | 17 | CNPJ, e-mail e telefone formatados: 0 |

As quatro ocorrências de formato CNJ da legislação estão no arquivo correspondente à CLT; seus chunks reproduzem esse conteúdo. Não se somam as três linhas como 12 processos independentes. O padrão, sozinho, não determina se o identificador é real nem se caracteriza exposição indevida. A ocorrência de CPF na demo e os números dos casos de intenção precisam permanecer identificados como exemplos de teste e passar pelas guardas da aplicação. Seus valores não são reproduzidos nesta documentação.

Os textos das perguntas reservadas e das referências de legislação não entraram nessa varredura: na evidência, seu resultado de padrões é `null`, e não zero. A checagem também não detecta todos os formatos de telefone, nomes, endereços ou narrativas de saúde. Ausência desses cinco padrões não comprova anonimização completa.

### Ensaio do helper textual nos sintéticos

O ensaio usa `worker/leitura/anonimizador.py`, separadamente do fluxo de trechos de `worker/leitura/extracao.py`.

| Documento fictício | Máscaras aplicadas pelo helper | Nomes do gabarito ainda presentes |
|---|---|---:|
| Acórdão de gestante | 1 processo e 4 ocorrências de nomes | 0 de 2 |
| Sentença de jornada noturna | 1 processo e 5 ocorrências de nomes | 0 de 2 |
| Sentença de justa causa | 1 processo e 7 ocorrências de nomes | 0 de 2 |
| Sentença de verbas rescisórias | 1 processo, 1 CPF e 7 ocorrências de nomes | 0 de 2 |

O primeiro ensaio deixou oito nomes do gabarito no texto. Ao estender o mascaramento às repetições no corpo e aos rótulos de assinatura e recurso, a contagem caiu para zero. As máscaras incluem repetições e empregadores. O [teste dos quatro PDFs](../tests/worker/test_lote_sintetico.py) também verifica os textos extraídos pelo leitor nativo. Nomes sem rótulo, dados indiretos e narrativas de saúde ainda exigem a revisão descrita no [protocolo do acervo](datasheet.md).

O recorte de ementas usa outra política, documentada em `corpus/jurisprudencia/README.md`. Seu relatório histórico registra 1.299 descartes por provável nome próprio, 1.485 por ausência de ementa, 103 por iniciais, 167 por empresa, 24 por duplicidade e um por saúde; registra ainda 14 máscaras de processo. Essas são contagens de uma coleta anterior, não uma nova execução desse filtro nesta entrega.

## Lotes e versionamento

Não havia Parquet em `dados/raw/` nesta máquina. `treino/relatorios/esquemas.json` registra historicamente 23.770 linhas no lote RepoJus e validações anteriores dos outros conjuntos. O lote não foi revalidado sem seu arquivo de entrada. O inventário maior de jurisprudência e precedentes continua sendo uma declaração do manifesto, sem reconstrução dos índices ou download do material externo.

A legislação foi colocada diretamente no Git pela decisão 0006. O acervo processual deveria seguir os controles de anonimização e versionamento próprios; a configuração do remoto DVC, sozinha, não comprova acesso nem disponibilidade do lote. A auditoria encontrou zero ponteiros `dados/*.dvc` neste checkout e não tentou autenticar ou sincronizar o remoto.

O hash do teste reservado de legislação permanece `7d094eddf4d34e7e3ce0cc39045b425630170b501b20a8a29ed236500b5e8b74`. Nenhuma pergunta reservada, referência ou divisão foi alterada para produzir este relatório. As contagens históricas dos splits por processo não foram reproduzidas sem o lote bruto.

## Pendências para a entrega final

| Pendência | Evidência e próximo passo |
|---|---|
| Fotos reais e CER (#29/#88) | Há roteiro de 20 capturas, mas nenhuma foto real presente ou declarada. Coletar antes de comparar os leitores e pedir reavaliação do portão S5 |
| Aprovação dos rótulos | Os 105 pares NLI, 486 casos de intenção e gabaritos sintéticos continuam aguardando revisão |
| Publicação de documentos reais | Revisar nomes no corpo, entidades, endereço e saúde; não promover o resultado do helper isolado a lote anonimizado |
| Lote RepoJus reproduzível | Disponibilizar o arquivo e sua proveniência pelo fluxo compartilhado do grupo antes de refazer esquema, contagens e splits |
| Licença e atualização jurídica | Resolver as ressalvas declaradas do LawCodex e a revisão das fontes históricas com a Curadoria |
| Concordância humana | Dupla anotação e kappa foram cortados pela decisão 0015; não apresentar testes da fórmula como medição humana |

## Conferência e atualização

```bash
uv run python -m avaliacao.auditar_acervo --conferir
uv run python -m treino.teste_congelado
uv run pytest tests/avaliacao/test_auditar_acervo.py -q
```

Depois de uma mudança deliberada no acervo, regenere a evidência com `uv run python -m avaliacao.auditar_acervo` e revise as conclusões deste relatório e do datasheet. O modo de conferência é somente leitura: uma divergência deve motivar revisão, não atualização automática do teste reservado. A entrega documenta o estado técnico; aprovação do par, Curadoria e publicação continuam sendo etapas do projeto.
