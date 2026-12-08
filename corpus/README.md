# Catálogos de fases e provas

`catalogo/fases.yml` e `catalogo/checklists.yml` são a fonte única do conteúdo de RF05 e RF08 (#127). Cada texto conserva sua referência à CLT ou às súmulas. Backend e worker importam o mesmo carregador em `comum/catalogo.py`; o backend usa adaptadores que preservam as chaves `fases`, `proximos_passos_possiveis`, `por_pedido` e `itens`, acrescentando as fontes para exibição na tela.

Os catálogos antigos sem fontes foram removidos. Novos textos, fontes, títulos e versões devem ser alterados somente em `catalogo/`. Reinicie backend e worker após atualizar os YAMLs: o carregamento é armazenado em cache por processo. `aprovado: false` continua indicando revisão jurídica pendente; unificar os arquivos não aprova o conteúdo.
