"""Inventário reproduzível para o datasheet #36 e o relatório de dados #43, sem exportar textos ou identificadores.

    python -m avaliacao.auditar_acervo
    python -m avaliacao.auditar_acervo --conferir

Não baixa dados, carrega modelos, altera divisões ou substitui revisão humana de anonimização.
"""
from __future__ import annotations

import argparse
import configparser
import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[1]
SAIDA = Path("docs/evidencias/acervo.json")


@dataclass(frozen=True)
class Conjunto:
    nome: str
    caminho: str
    identificador: str
    textos: tuple[str, ...] = ()
    distribuicoes: tuple[str, ...] = ()
    rastreio: tuple[str, ...] = ()


CONJUNTOS = (
    Conjunto("legislacao_artigos", "dados/processed/legislacao/legislacao_artigos_completos.json", "artigo_id",
             ("texto_artigo_completo",), rastreio=("source", "sha256_fonte", "caminho_relativo")),
    Conjunto("legislacao_chunks_A", "dados/chunks/legislacao/chunks_A_artigo.json", "chunk_id", ("corpo_chunk",),
             rastreio=("source", "sha256_fonte", "artigo_id")),
    Conjunto("legislacao_chunks_D", "dados/chunks/legislacao/chunks_D_paragrafo_completo.json", "chunk_id", ("corpo_chunk",),
             rastreio=("source", "sha256_fonte", "artigo_id")),
    Conjunto("jurisprudencia_demo", "corpus/jurisprudencia/recorte_demo.jsonl", "id", ("texto",), ("tipo_fonte",),
             ("fonte", "versao")),
    Conjunto("verificador", "avaliacao/pares_ouro/verificador_v1.jsonl", "id", ("frase", "trecho"), ("rotulo", "status")),
    Conjunto("perguntas_demo", "avaliacao/agentes/perguntas_demo.jsonl", "id", ("pergunta",), ("acao_esperada",)),
    Conjunto("intencao", "avaliacao/dados/intencao/casos_v1.jsonl", "id", ("pergunta",), ("acao_esperada", "status")),
    Conjunto("legislacao_dev", "avaliacao/dados/legislacao/eval_dataset_dev_aprovado.json", "query_id"),
    Conjunto("legislacao_teste", "avaliacao/dados/legislacao/eval_dataset_test_aprovado.json", "query_id"),
    Conjunto("legislacao_referencias", "avaliacao/dados/legislacao/referencias_aprovadas.json", "referencia_id"),
)
ROTULOS = {
    "tipo_fonte": {"lei", "sumula", "oj", "ementa"},
    "rotulo": {"sustenta", "contradiz", "nao_trata"},
    "acao_esperada": {"responder", "orientar_sem_aconselhar", "consulta_individual", "fora_escopo",
                      "outra_jurisdicao", "institucional"},
}
# Sinais estreitos e explícitos. Nomes, endereços e saúde fora destes padrões exigem revisão humana.
PADROES = {
    "cpf_formatado": re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b"),
    "cnpj_formatado": re.compile(r"\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "processo_cnj": re.compile(r"\b\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}\b"),
    "telefone_formatado": re.compile(r"\(\d{2}\)\s*9?\d{4}[-\s]\d{4}\b"),
}


def sha256(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def hash_json(dados) -> str:
    return sha256(json.dumps(dados, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def _rotulo(campo: str, valor) -> str:
    if campo == "status":
        if not isinstance(valor, str) or not valor.strip():
            return "sem_status"
        texto = valor.lower()
        if "rascunho" in texto or "aguarda" in texto or "pendente" in texto:
            return "rascunho_ou_pendente"
        if "aprovado" in texto or "aprovada" in texto:
            return "aprovacao_declarada_no_arquivo"
        return "outro"
    return valor if isinstance(valor, str) and valor in ROTULOS.get(campo, set()) else "outro"


def analisar(raiz: Path, conjunto: Conjunto) -> dict:
    caminho = raiz / conjunto.caminho
    if not caminho.is_file():
        return {"caminho": conjunto.caminho, "disponivel": False, "registros": None}
    bruto = caminho.read_bytes()
    try:
        texto = bruto.decode("utf-8")
        dados = ([json.loads(li) for li in texto.splitlines() if li.strip()] if caminho.suffix == ".jsonl"
                 else json.loads(texto))
    except (ValueError, UnicodeError):
        raise ValueError(f"Dados inválidos em {conjunto.caminho}; conteúdo omitido.") from None
    if not isinstance(dados, list) or any(not isinstance(item, dict) for item in dados):
        raise ValueError(f"Esperada uma lista de registros em {conjunto.caminho}.")
    ids = [str(item[conjunto.identificador]) for item in dados if item.get(conjunto.identificador) not in (None, "")]
    distribuicoes = {campo: dict(sorted(Counter(_rotulo(campo, item.get(campo)) for item in dados).items()))
                     for campo in conjunto.distribuicoes}
    sinais = {categoria: 0 for categoria in PADROES}
    for item in dados:
        for campo in conjunto.textos:
            valor = item.get(campo)
            if isinstance(valor, str):
                for categoria, padrao in PADROES.items():
                    sinais[categoria] += sum(1 for _ in padrao.finditer(valor))
    resultado = {"caminho": conjunto.caminho, "disponivel": True, "registros": len(dados), "bytes": len(bruto),
                 "sha256_arquivo": sha256(bruto), "sha256_conteudo_json": hash_json(dados),
                 "ids_ausentes": len(dados) - len(ids), "ids_duplicados": len(ids) - len(set(ids)),
                 "distribuicoes": distribuicoes, "sinais_identificadores": sinais if conjunto.textos else None,
                 "campos_textuais_verificados": list(conjunto.textos),
                 "rastreio_ausente": {c: sum(item.get(c) in (None, "") for item in dados) for c in conjunto.rastreio}}
    if conjunto.nome == "legislacao_artigos":
        resultado["normas_distintas"] = len({item["caminho_relativo"] for item in dados if item.get("caminho_relativo")})
    return resultado


def sinteticos(raiz: Path) -> dict:
    from worker.leitura.anonimizador import anonimizar_texto

    pasta = raiz / "avaliacao/multimodal/documentos"
    arquivos = sorted(pasta.glob("*.txt"))
    gabarito = pasta / "gabarito.json"
    rotulos = {}
    dados = {}
    if gabarito.is_file():
        dados = json.loads(gabarito.read_text(encoding="utf-8"))
        tipos = {"sentenca", "recurso_ordinario", "agravo_peticao", "embargos_declaracao", "ata_audiencia"}
        rotulos = dict(sorted(Counter(d.get("tipo_documento") if d.get("tipo_documento") in tipos else "outro"
                                     for k, d in dados.items() if not k.startswith("_") and isinstance(d, dict)).items()))
    mascaramento = []
    for arquivo in arquivos:
        texto, contagens = anonimizar_texto(arquivo.read_text(encoding="utf-8"))
        nomes = dados.get(arquivo.stem, {}).get("nomes", [])
        normalizado = " ".join(texto.casefold().split())
        mascaramento.append({"documento": arquivo.stem, "mascaras_por_categoria": contagens,
                             "nomes_no_gabarito": len(nomes),
                             "nomes_ainda_presentes": sum(" ".join(nome.casefold().split()) in normalizado for nome in nomes)})
    return {"documentos": len(arquivos), "tipos_declarados": rotulos,
            "sha256_textos_normalizados": sha256("\n".join(
                sha256(p.read_text(encoding="utf-8").encode("utf-8")) for p in arquivos).encode("utf-8")),
            "ensaio_anonimizador": mascaramento,
            "observacao": "Documentos fictícios com identificadores deliberados para testes; "
                          "não são fotos reais nem autos públicos. Ensaio do anonimizador textual, não de todo o pipeline."}


def estado_local(raiz: Path) -> dict:
    pasta = raiz / "dados/raw/fotos_grupo"
    gabarito = pasta / "gabarito.json"
    fotos = json.loads(gabarito.read_text(encoding="utf-8")).get("fotos", []) if gabarito.is_file() else []
    presentes = 0
    for foto in fotos:
        nome = foto.get("arquivo")
        if not isinstance(nome, str):
            continue
        caminho = (pasta / nome).resolve()
        if caminho.is_relative_to(pasta.resolve()) and caminho.is_file():
            presentes += 1
    config = configparser.ConfigParser()
    configuracao_valida = True
    try:
        config.read(raiz / ".dvc/config", encoding="utf-8")
    except configparser.Error:
        configuracao_valida = False
        config = configparser.ConfigParser()  # Uma linha inválida pode conter credenciais: não exportá-la.
    return {"fotos_planejadas": len(fotos), "fotos_declaradas_capturadas": sum(f.get("capturada") is True for f in fotos),
            "arquivos_foto_presentes": presentes,
            "lotes_parquet_presentes": sum(1 for _ in (raiz / "dados/raw").rglob("*.parquet")),
            "ponteiros_dvc_em_dados": sum(1 for _ in (raiz / "dados").glob("*.dvc")),
            "remoto_dvc_configurado": bool(config.get("core", "remote", fallback="")),
            "configuracao_dvc_valida": configuracao_valida,
            "remoto_dvc_testado": False}


def auditar(raiz: Path = RAIZ) -> dict:
    from treino.teste_congelado import verificar

    congelado = raiz / "avaliacao/dados/legislacao/teste_congelado.json"
    teste = {"verificado": False}
    if congelado.is_file():
        ok, atual, esperado = verificar(congelado.parent)
        teste = {"verificado": True, "integro": ok, "sha256_atual": atual, "sha256_registrado": esperado,
                 "congelado_em": json.loads(congelado.read_text(encoding="utf-8"))["congelado_em"]}
    return {"versao_auditoria": 1,
            "gerado_em": datetime.now(ZoneInfo("America/Sao_Paulo")).isoformat(timespec="seconds"),
            "conjuntos": {c.nome: analisar(raiz, c) for c in CONJUNTOS},
            "sinteticos": sinteticos(raiz), "teste_legislacao": teste, "estado_local": estado_local(raiz),
            "limites": ["Contagens e padrões não demonstram anonimização completa nem aprovação da Curadoria.",
                        "Somente os campos textuais listados foram examinados; nomes, endereços e saúde exigem revisão própria.",
                        "Nenhum texto, id de registro, correspondência de padrão ou credencial do remoto é exportado.",
                        "O estado local não é comparado no CI; dados raw não são versionados no Git."]}


def comparavel(auditoria: dict) -> dict:
    conjuntos = {nome: {k: v for k, v in dados.items() if k not in {"bytes", "sha256_arquivo"}}
                 for nome, dados in auditoria["conjuntos"].items()}
    return {"versao_auditoria": auditoria["versao_auditoria"], "conjuntos": conjuntos,
            "sinteticos": auditoria["sinteticos"], "teste_legislacao": auditoria["teste_legislacao"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--conferir", action="store_true", help="compara dados versionados com a evidência sem reescrevê-la")
    args = parser.parse_args()
    resultado = auditar()
    destino = RAIZ / SAIDA
    if args.conferir:
        if not destino.is_file() or comparavel(json.loads(destino.read_text(encoding="utf-8"))) != comparavel(resultado):
            parser.exit(1, "Auditoria desatualizada: revise o acervo, o datasheet e o relatório "
                          "antes de regenerar a evidência.\n")
        print("Auditoria do acervo: evidência confere com os dados versionados.")
    else:
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("Evidência agregada em docs/evidencias/acervo.json; revisão humana continua necessária.")


if __name__ == "__main__":
    main()
