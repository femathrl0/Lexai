"""Fonte única de fases e checklists, sem dependências de modelos ou índices jurídicos."""
from functools import lru_cache
from pathlib import Path

import yaml

PASTA = Path(__file__).resolve().parents[1] / "corpus" / "catalogo"


@lru_cache(maxsize=4)
def carregar(pasta: Path = PASTA) -> tuple[dict, dict]:
    fases = yaml.safe_load((pasta / "fases.yml").read_text(encoding="utf-8"))
    checklists = yaml.safe_load((pasta / "checklists.yml").read_text(encoding="utf-8"))
    return fases, checklists


def fases_api(pasta: Path = PASTA) -> dict:
    fases, _ = carregar(pasta)
    itens = []
    for tipo, dados in fases["tipos"].items():
        passos = [{"texto": p["texto"], "fonte": dict(p["fonte"])} for p in dados["passos"]]
        aviso = next((p["texto"] for p in passos if str(p["fonte"].get("sumula")) == "425"), None)
        itens.append({"id": tipo, "tipo_documento": tipo, "fase": dados["fase"],
                      "titulo": dados.get("titulo", tipo.replace("_", " ").capitalize()),
                      "resumo": passos[0]["texto"] if passos else "",
                      "proximos_passos_possiveis": [p["texto"] for p in passos],
                      "passos": passos, "aprovado": bool(fases["aprovado"])})
        if aviso:
            itens[-1]["aviso_sumula_425"] = aviso
    return {"versao": fases["versao"], "aprovado": bool(fases["aprovado"]), "fases": itens}


def checklists_api(pasta: Path = PASTA) -> dict:
    _, checklists = carregar(pasta)
    return {"versao": checklists["versao"], "aprovado": bool(checklists["aprovado"]), "por_pedido": [
        {"id": p["id"], "titulo": p.get("titulo", p["id"].replace("_", " ").capitalize()),
         "itens": [p["texto"]], "fonte": dict(p["fonte"]), "termos": list(p["termos"]),
         "aprovado": bool(checklists["aprovado"])}
        for p in checklists["pedidos"]
    ]}
