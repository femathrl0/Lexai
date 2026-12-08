"""Prepara a coleta e compara os dois leitores em fotos reais de documentos fictícios (#88)."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[2]
FONTES = Path(__file__).with_name("documentos")
PASTA = RAIZ / "dados/raw/fotos_grupo"
CONDICOES = ("boa_luz", "sombra", "inclinada", "cortada", "desfocada", "duas_paginas", "amassada")


def preparar(pasta: Path = PASTA) -> dict:
    from .gerar_conjunto import gerar_pdf_nativo

    pasta.mkdir(parents=True, exist_ok=True)
    gabarito = pasta / "gabarito.json"
    if gabarito.exists():
        raise ValueError("Já existe gabarito nesta pasta. Preserve a coleta ou escolha outra pasta.")
    imprimir = pasta / "imprimir"
    imprimir.mkdir(exist_ok=True)
    docs = sorted(FONTES.glob("*.txt"))
    for doc in docs:
        gerar_pdf_nativo(doc.read_text(encoding="utf-8"), imprimir / f"{doc.stem}.pdf")
    fotos = []
    for i in range(20):
        doc = docs[(i // 5) % len(docs)].stem
        condicao = CONDICOES[i % len(CONDICOES)]
        refs = [{"documento": doc, "paginas": [1]}]
        if condicao == "duas_paginas":
            refs.append({"documento": docs[((i // 5) + 1) % len(docs)].stem, "paginas": [1]})
        fotos.append({"id": f"foto_{i + 1:02d}", "arquivo": f"foto_{i + 1:02d}.jpg", "origem": "camera",
                      "capturada": False, "condicao": condicao, "referencias": refs,
                      "esperado": "recusar" if condicao in {"cortada", "desfocada"} else "aceitar"})
    dados = {"versao": 1, "tipo": "fotos_reais_documentos_sinteticos", "fotos": fotos}
    gabarito.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    linhas = ["# Coleta #88 — pendente", "", "Imprima os quatro PDFs de imprimir/. Use somente estes documentos fictícios.",
              "Fotografe as páginas indicadas com o celular. Não fotografe documentos reais de usuários.",
              "Sombra e inclinação devem manter o texto legível; faça o corte e o desfoque claramente ilegíveis.",
              "Na condição duas_paginas, coloque as duas folhas indicadas lado a lado, sem sobreposição.",
              "Renomeie cada foto como abaixo e marque capturada=true no gabarito após copiar o arquivo.",
              "Fixe o esperado antes de executar o OCR; não o altere para acompanhar a decisão do leitor.", "",
              "| Arquivo | Condição | Folhas | Esperado |", "|---|---|---|---|"]
    for foto in fotos:
        folhas = "; ".join(f"{r['documento']}.pdf, página 1" for r in foto["referencias"])
        linhas.append(f"| {foto['arquivo']} | {foto['condicao']} | {folhas} | {foto['esperado']} |")
    linhas += ["", "Nenhuma foto foi capturada nem avaliada por este comando. Não há CER medido ainda.",
               "Guarde esta pasta fora do Git (DVC ou pasta compartilhada); versione somente o relatório agregado."]
    (pasta / "COLETA.md").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return dados


def caminho_seguro(pasta: Path, nome: str) -> Path:
    caminho = (pasta / nome).resolve()
    if not caminho.is_relative_to(pasta.resolve()):
        raise ValueError("Arquivo fora da pasta da coleta.")
    if not caminho.is_file():
        raise ValueError(f"Arquivo não encontrado: {nome}")
    return caminho


def validar(pasta: Path) -> list[dict]:
    from PIL import Image

    dados = json.loads((pasta / "gabarito.json").read_text(encoding="utf-8"))
    if dados.get("tipo") != "fotos_reais_documentos_sinteticos" or dados.get("versao") != 1:
        raise ValueError("Gabarito incompatível com a coleta de fotos reais.")
    fotos = dados.get("fotos", [])
    if len(fotos) < 20:
        raise ValueError("A coleta precisa de pelo menos 20 fotos reais.")
    ids, hashes, condicoes = set(), set(), set()
    for foto in fotos:
        if foto.get("origem") != "camera" or foto.get("capturada") is not True:
            raise ValueError(f"Coleta pendente: {foto.get('id')} ainda não foi marcada como capturada com celular.")
        if not foto.get("id") or foto["id"] in ids:
            raise ValueError("Cada foto precisa de id único.")
        ids.add(foto["id"])
        if foto.get("condicao") not in CONDICOES or foto.get("esperado") not in {"aceitar", "recusar"}:
            raise ValueError("Condição ou decisão esperada inválida.")
        condicoes.add(foto["condicao"])
        caminho = caminho_seguro(pasta, foto["arquivo"])
        digest = hashlib.sha256(caminho.read_bytes()).hexdigest()
        if digest in hashes:
            raise ValueError("Há imagens duplicadas na coleta; cada foto deve ser uma captura distinta.")
        hashes.add(digest)
        with Image.open(caminho) as imagem:
            imagem.verify()
        if not foto.get("referencias"):
            raise ValueError("Falta indicar as páginas de referência.")
        for ref in foto["referencias"]:
            if not (FONTES / f"{ref['documento']}.txt").is_file() or Path(ref["documento"]).name != ref["documento"]:
                raise ValueError("A referência deve ser um dos quatro documentos fictícios.")
            if not ref.get("paginas") or any(type(p) is not int or p < 1 for p in ref["paginas"]):
                raise ValueError("As páginas de referência devem ser números positivos.")
            caminho_seguro(pasta, f"imprimir/{ref['documento']}.pdf")
    if condicoes != set(CONDICOES):
        raise ValueError("Faltam condições de captura previstas na issue #88.")
    return fotos


def avaliar_fotos(pasta: Path, leitores=None) -> dict:
    from worker.leitura.leitor import ler_documento, ler_pdf
    from worker.leitura.leitor_multimodal import ler

    from .avaliar_leitura import cer, wer

    fotos = validar(pasta)
    leitores = leitores or {
        "em_uso": lambda nome, arq: ler_documento(nome, str(arq)),
        "candidato": lambda nome, arq: ler(nome, arq),
    }
    referencias = {}
    linhas = []
    for foto in fotos:
        textos = []
        for ref in foto["referencias"]:
            doc = ref["documento"]
            if doc not in referencias:
                referencias[doc] = ler_pdf("referencia", str(pasta / "imprimir" / f"{doc}.pdf"))
            paginas = {p.numero: p for p in referencias[doc].paginas}
            for numero in ref["paginas"]:
                if numero not in paginas:
                    raise ValueError(f"Página {numero} não existe em {doc}.")
                textos.extend(b.texto for b in paginas[numero].blocos)
        referencia = "\n".join(textos)
        if not referencia.strip():
            raise ValueError(f"Referência vazia para {foto['id']}.")
        arq = caminho_seguro(pasta, foto["arquivo"])
        for nome, leitor in leitores.items():
            leitura = leitor(foto["id"], arq)  # Motor ausente é erro de execução, nunca recusa correta.
            documento = getattr(leitura, "documento", leitura)
            legivel = getattr(leitura, "legivel", documento.qualidade_leitura >= 0.5)
            texto = "\n".join(b.texto for p in documento.paginas for b in p.blocos)
            linhas.append({"foto": foto["id"], "sha256": hashlib.sha256(arq.read_bytes()).hexdigest(),
                           "leitor": nome, "condicao": foto["condicao"], "esperado": foto["esperado"],
                           "decisao": "aceitar" if legivel else "recusar", "cer": round(cer(referencia, texto), 4),
                           "wer": round(wer(referencia, texto), 4)})
    resumo = {}
    for nome in leitores:
        ls = [li for li in linhas if li["leitor"] == nome]
        aceitas = [li for li in ls if li["decisao"] == "aceitar"]
        resumo[nome] = {"fotos": len(ls), "aceitas": len(aceitas),
                        "cer_aceitas": round(mean(li["cer"] for li in aceitas), 4) if aceitas else None,
                        "wer_aceitas": round(mean(li["wer"] for li in aceitas), 4) if aceitas else None,
                        "ruins_recusadas": sum(li["decisao"] == li["esperado"] == "recusar" for li in ls),
                        "ruins_aceitas": sum(li["decisao"] == "aceitar" and li["esperado"] == "recusar" for li in ls),
                        "boas_recusadas": sum(li["decisao"] == "recusar" and li["esperado"] == "aceitar" for li in ls)}
    pacotes = {}
    for pacote in ("paddleocr", "rapidocr", "rapidfuzz", "opencv-python-headless"):
        try:
            pacotes[pacote] = version(pacote)
        except PackageNotFoundError:
            pacotes[pacote] = "não instalado"
    return {"data": datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat(),
            "tipo": "fotos_reais_documentos_sinteticos", "linhas": linhas, "resumo": resumo,
            "pacotes": pacotes,
            "referencias_sha256": {doc: hashlib.sha256((pasta / "imprimir" / f"{doc}.pdf").read_bytes()).hexdigest()
                                   for doc in referencias},
            "observacao": "CER/WER médios apenas das fotos aceitas; recusas são contadas separadamente. "
            "Referência: texto nativo das páginas impressas. A origem de câmera é declarada pelo coletor."}


def relatorio_md(resultado: dict) -> str:
    out = [f"# Fotos reais do grupo — {resultado['data']}", "", resultado["observacao"], "",
           "| Leitor | Fotos | Aceitas | CER aceitas | WER aceitas | Ruins recusadas | Ruins aceitas | Boas recusadas |",
           "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for nome, r in resultado["resumo"].items():
        out.append(f"| {nome} | {r['fotos']} | {r['aceitas']} | {r['cer_aceitas']} | {r['wer_aceitas']} | "
                   f"{r['ruins_recusadas']} | {r['ruins_aceitas']} | {r['boas_recusadas']} |")
    out += ["", "A seleção das três fotos para demo e a aprovação do portão #35 exigem revisão do grupo.", ""]
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("acao", choices=["preparar", "validar", "avaliar"])
    parser.add_argument("--pasta", type=Path, default=PASTA)
    args = parser.parse_args()
    try:
        if args.acao == "preparar":
            preparar(args.pasta)
            print(f"PDFs e roteiro de 20 capturas em {args.pasta}. Coleta e métricas ainda pendentes.")
        elif args.acao == "validar":
            print(f"{len(validar(args.pasta))} fotos prontas para avaliação.")
        else:
            resultado = avaliar_fotos(args.pasta)
            destino = Path(__file__).with_name("resultados") / f"{resultado['data']}_fotos_reais"
            destino.with_suffix(".json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
            destino.with_suffix(".md").write_text(relatorio_md(resultado), encoding="utf-8")
            print(relatorio_md(resultado))
    except (ValueError, FileNotFoundError, ImportError) as erro:
        parser.exit(2, f"Avaliação não concluída: {erro}\n")


if __name__ == "__main__":
    main()
