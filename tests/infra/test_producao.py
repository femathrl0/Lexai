"""A configuração de produção não pode divergir da de desenvolvimento no que já quebrou uma vez."""
from __future__ import annotations

from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[2]


def _comando_armazenamento(arquivo: str) -> str:
    compose = yaml.safe_load((RAIZ / "infra" / arquivo).read_text(encoding="utf-8"))
    return " ".join(compose["services"]["minio"]["command"])


def test_armazenamento_de_producao_tem_volumes_para_todos_os_buckets():
    # Com o padrão de 8 volumes, o primeiro bucket reserva 7 e os outros (entrada dos uploads) dão 500.
    assert "-volume.max=100" in _comando_armazenamento("docker-compose.yml")
    assert "-volume.max=100" in _comando_armazenamento("docker-compose.prod.yml")


def test_imagem_do_backend_leva_o_catalogo():
    # backend/main.py serve /catalogo/fases e /catalogo/checklists lendo corpus/catalogo (comum/catalogo.py).
    dockerfile = (RAIZ / "infra" / "docker" / "backend.Dockerfile").read_text(encoding="utf-8")
    assert "COPY corpus/catalogo corpus/catalogo" in dockerfile
