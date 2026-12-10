# Apresentação final

Deck da banca de 15/12/2026 em [Marp](https://marp.app): `slides.md` é a fonte, `tema.css` o tema, `img/` os diagramas,
gráficos e capturas. Publicado no GitHub Pages pelo workflow `apresentacao.yml` (HTML e PDF).

```bash
cd apresentacao
npm ci
npm run ver      # servidor local com recarga
npm run build    # dist/index.html e dist/lexai-apresentacao.pdf
```

As notas do apresentador ficam nos comentários de cada slide (no HTML, tecla `P` abre a visão do apresentador).
Os números vêm de `graficos.py` (cada um com o arquivo de origem) e de `custos.md`; `tests/apresentacao/` confere tudo.
