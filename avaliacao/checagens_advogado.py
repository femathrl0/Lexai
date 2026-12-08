"""As reprovações do advogado como checagens reproduzíveis (F3), aplicadas às respostas novas dos dois motores.

Na revisão de 25 respostas (`dados/relatorios/integracao/juiz/diagnostico_especialista_27b.csv`), o advogado marcou
11 categorias de erro. Cinco viram regra, com o validador v3 (`guardas.alertas_v3`):

| categoria | alerta do validador v3 |
|---|---|
| citacao | lei_citada_com_decisao ou citacao_em_lote |
| memoria | norma_fora_das_fontes (norma citada que nenhuma fonte entregue traz) |
| sem_marcacao_fonte | sem_marcacao_fonte |
| abertura | abertura_categorica |
| vazamento_interno | metadado_interno (não estava na revisão; é regra do validador) |

As outras sete (`NAO_AUTOMATIZADAS`) pedem julgamento jurídico e ficam para a revisão humana.

Os erros graves já achados no projeto (conjunto `regressao`) acrescentam quatro checagens, com regras que já existiam:
`inversao` (procedente/improcedente, deferido/indeferido, percentual: `verificador_v36.checar_regras_graves`),
`numero_divergente` (número com unidade ausente do trecho citado: a regra de números da Validação dos agentes),
`sentenca_alheia` (pergunta sobre o documento e frase sobre "a sentença" ou "o juiz" sustentada só por decisão de
outro processo: issue #124) e `fonte_errada` (a fonte obrigatória do caso não foi citada: o art. 542 no lugar do 895).
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DIAGNOSTICO = RAIZ / "dados" / "relatorios" / "integracao" / "juiz" / "diagnostico_especialista_27b.csv"
CATEGORIAS = ("citacao", "memoria", "sem_marcacao_fonte", "abertura", "vazamento_interno")
NAO_AUTOMATIZADAS = ("mecanismo", "escopo", "recall", "ruido", "precedente", "fronteira", "obs_fora_do_tema")
EXTRAS_REGRESSAO = ("inversao", "numero_divergente", "sentenca_alheia", "fonte_errada")
GRAVES = ("citacao", "memoria", "inversao", "numero_divergente", "sentenca_alheia", "fonte_errada")

SENTENCA = re.compile(r"\b(?:a|na|da) (?:sua )?senten[çc]a\b|\bo juiz\b|\ba ju[íi]za\b|\bo tribunal\b", re.IGNORECASE)


def _norm(s: str) -> str:
    s = (s or "").replace("º", "").replace("°", "").replace("ª", "")  # antes do NFKD, que faria "º" virar "o"
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def _artigo(rotulo: str) -> str | None:
    from worker.evidencia import guardas as g

    m = re.search(r"\bart\S*\s*\S+", rotulo, re.IGNORECASE)
    return g._normaliza_artigo(m.group(0)) if m else None


def fonte_cobre(esperada: str, fonte: str) -> bool:
    """A fonte (rótulo ou referência) é a esperada? 'CLT, Art. 477' cobre 'CLT, Art. 477, § 6º', não 'CLT, Art. 47'."""
    e, f = _norm(esperada).rstrip("."), _norm(fonte)
    if re.search(rf"(?<![\w]){re.escape(e)}(?![\d\w-])", f):
        return True
    # Formatos diferentes do mesmo dispositivo: "CLT, Art. 73" (demo) e "Art. 73 da CLT" (rótulo do v3.6)
    from worker.evidencia import guardas as g

    codigos = g.artigos_de_codigo(esperada)
    if codigos and codigos & g.artigos_de_codigo(fonte):
        return True
    leis = {n for t, n in g.normas_citadas(esperada) if t == "lei"}
    return bool(leis & {n for t, n in g.normas_citadas(fonte) if t == "lei"}) and _artigo(esperada) == _artigo(fonte)


def _citadas(frase: str, fontes: list[dict]) -> list[dict]:
    from worker.evidencia import guardas as g

    return [fontes[n - 1] for n in sorted({int(x) for x in g.CITACAO.findall(frase)}) if 1 <= n <= len(fontes)]


def checar(texto: str, fontes: list[dict], *, com_documento: bool = False,
           fontes_esperadas: Iterable[str] = ()) -> dict[str, bool]:
    """Categorias de erro presentes na resposta. `fontes`: no formato do validador v3 (texto, caminho, artigo_ref,
    tipo, nome_citacao), na ordem dos marcadores [Fonte N]."""
    from worker.evidencia import guardas as g
    from worker.evidencia.agentes.validacao import numeros_ausentes
    from worker.evidencia.pipeline import dividir_em_frases
    from worker.evidencia.verificador_v36 import checar_regras_graves

    frases = dividir_em_frases(texto or "")
    codigos = {a["codigo"] for a in g.alertas_v3(texto or "", fontes, frases, juridicas=True)}
    c = dict(citacao=bool({"lei_citada_com_decisao", "citacao_em_lote"} & codigos),
             memoria="norma_fora_das_fontes" in codigos, sem_marcacao_fonte="sem_marcacao_fonte" in codigos,
             abertura="abertura_categorica" in codigos, vazamento_interno="metadado_interno" in codigos,
             inversao=False, numero_divergente=False, sentenca_alheia=False, fonte_errada=False)
    citadas_todas: list[dict] = []
    for frase in frases:
        citadas = _citadas(frase, fontes)
        citadas_todas += citadas
        for f in citadas:
            if checar_regras_graves(frase, f.get("texto") or ""):
                c["inversao"] = True
            if f.get("tipo") != "jurisprudencia" and numeros_ausentes(frase, f.get("texto") or ""):
                c["numero_divergente"] = True
        if com_documento and citadas and all(f.get("tipo") == "jurisprudencia" for f in citadas) and SENTENCA.search(frase):
            c["sentenca_alheia"] = True
    esperadas = list(fontes_esperadas)
    if esperadas:
        rotulos = [str(f.get("referencia") or f.get("nome_citacao") or "") for f in citadas_todas]
        c["fonte_errada"] = not any(fonte_cobre(e, r) for e in esperadas for r in rotulos)
    return c


def erro_grave(checagens: dict[str, bool]) -> bool:
    return any(checagens.get(k) for k in GRAVES)
