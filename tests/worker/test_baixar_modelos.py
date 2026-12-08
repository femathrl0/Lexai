"""baixar_modelos: a revisão fixada vira também a `main` do cache, porque os carregadores pedem o repo sem revisão."""
import sys
from types import SimpleNamespace

from worker import baixar_modelos


def test_revisao_fixada_vira_ref_main(tmp_path, monkeypatch):
    snap = tmp_path / "models--BAAI--bge-m3" / "snapshots" / "abc123"
    snap.mkdir(parents=True)
    # O huggingface_hub só existe no grupo do worker; o teste não depende dele.
    monkeypatch.setitem(sys.modules, "huggingface_hub",
                        SimpleNamespace(snapshot_download=lambda repo, revision=None: str(snap)))
    monkeypatch.setattr("worker.modelos.registro.carregar_em_uso",
                        lambda: {"embeddings": SimpleNamespace(repo="BAAI/bge-m3", revisao="abc123")})
    baixar_modelos.main()
    assert (tmp_path / "models--BAAI--bge-m3" / "refs" / "main").read_text() == "abc123"
