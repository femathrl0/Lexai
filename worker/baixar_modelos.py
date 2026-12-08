"""Baixa os pesos das versões em uso (revisões fixadas em worker/modelos/em_uso.yml) para o cache do Hugging Face
(`HF_HOME`, um volume no contêiner). Rodar uma vez por servidor: `docker compose run --rm worker python -m
worker.baixar_modelos`."""
from __future__ import annotations

from pathlib import Path


def main() -> None:
    from huggingface_hub import snapshot_download

    from worker.modelos.registro import carregar_em_uso

    for nome, m in carregar_em_uso().items():
        if m.repo:
            print(f"{nome}: {m.repo}@{(m.revisao or 'main')[:8]}", flush=True)
            pasta = Path(snapshot_download(m.repo, revision=m.revisao))
            if m.revisao:
                # Baixado por hash, o cache não ganha refs/main; os carregadores pedem o repo sem revisão e, com
                # HF_HUB_OFFLINE=1, falhariam. A revisão fixada passa a ser a "main" deste servidor.
                ref = pasta.parent.parent / "refs" / "main"
                ref.parent.mkdir(exist_ok=True)
                ref.write_text(pasta.name)


if __name__ == "__main__":
    main()
