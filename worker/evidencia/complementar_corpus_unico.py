"""Busca complementar do v3.6 (2ª passada) sobre o corpus unificado `corpus_juridico`, só a versão em uso.

A `BuscaComplementar` original (`complementar.py`) lê as tabelas antigas `lex_clt.*` e `lex_precedentes.*`, que não
existem no banco do Lexai. Esta subclasse refaz as três buscas (artigo de código, artigo de lei, precedente) em SQL sobre
`corpus_juridico WHERE estado = 'em_uso'`, sem editar o original nem as peças congeladas do v3.6: entra por injeção
(`Servico(busca_complementar=...)`, `ExecutorFerramentas(busca_complementar=...)`), em `worker/motores.py`.

No corpus unificado a lei se identifica pela `referencia` ("CLT, Art. 477", "Lei 8.036/1990 (FGTS), Art. 18",
"lei-10101-2000, Art. 1") e o precedente também ("Súmula 437 do TST"). A fonte devolvida traz `artigo_ref` e um
`caminho_relativo` no formato que as guardas v3 usam para reconhecer a norma nas fontes ("...-8036-1990.md",
"codigos/consolidacao-das-leis-do-trabalho.md").
"""
from __future__ import annotations

import re
from collections.abc import Callable

from . import guardas as g
from .complementar import CAMINHO_CF, BuscaComplementar

PREFIXOS_CODIGO = {"CLT": "CLT", "CF": "Constituição Federal"}  # CPC e CC não estão no corpus
TIPOS_PRECEDENTE = {"sumula": ("sumula", "sumula"), "oj": ("oj", "orientacao_jurisprudencial"),
                    "tema": ("tema_repetitivo", "tema_repetitivo")}
EM_USO = "FROM corpus_juridico WHERE estado = 'em_uso'"


def _partes(referencia: str) -> tuple[str, str | None]:
    """'CLT, Art. 71' → ('CLT', 'Art. 71'); 'Súmula 6 do TST' → ('Súmula 6 do TST', None)."""
    prefixo, _, artigo = (referencia or "").partition(", Art")
    return prefixo.strip(), (f"Art{artigo}".strip() if artigo else None)


def _numero_lei(prefixo: str) -> str | None:
    m = re.search(r"(\d[\d.]*)", prefixo)
    return m.group(1).replace(".", "").lstrip("0") if m else None


def _caminho_lei(prefixo: str) -> str:
    numero = _numero_lei(prefixo) or "x"
    ano = re.search(r"(?:/|-)(\d{4})\b", prefixo)
    return f"leis/lei-{numero}-{ano.group(1) if ano else 'x'}.md"


class BuscaComplementarCorpusUnico(BuscaComplementar):
    """Mesma interface da `BuscaComplementar` (`buscar`), sobre o `RecuperadorCorpusUnico` (conexão e `vetor`)."""

    def _leis(self) -> list[tuple[str, str]]:
        if not hasattr(self, "_cache_leis"):
            self._cache_leis = [(i, ref) for i, ref in self.r.conexao.execute(
                f"SELECT id, referencia {EM_USO} AND tipo_fonte = 'lei'").fetchall()]
        return self._cache_leis

    def _unidade(self, cid: str, fonte: str, metadata: Callable[[str], dict]) -> dict | None:
        """A unidade no formato do Recuperador; `metadata(referencia)` monta os campos que o prompt e as guardas leem."""
        linha = self.r.conexao.execute(
            f"SELECT id, referencia, COALESCE(texto_entrega, texto) {EM_USO} AND id = %s", (cid,)).fetchone()
        if linha is None:
            return None
        return dict(fonte=fonte, unidade=linha[0], texto=linha[2], metadata=metadata(linha[1]))

    def _unidade_lei(self, cid: str, caminho: str) -> dict | None:
        return self._unidade(cid, "legislacao", lambda ref: dict(artigo_ref=_partes(ref)[1], caminho_relativo=caminho,
                                                                   referencia=ref))

    def artigo_de_codigo(self, codigo, artigo):
        prefixo = PREFIXOS_CODIGO.get(codigo)
        if prefixo is None:
            return None
        caminho = CAMINHO_CF if codigo == "CF" else f"codigos/{g.CODIGOS[codigo][0]}.md"
        for cid, ref in self._leis():
            pre, art = _partes(ref)
            if pre == prefixo and g._normaliza_artigo(art) == artigo:
                return self._unidade_lei(cid, caminho)
        return None

    def artigo_de_lei(self, numero, pergunta):
        """Artigo da lei mais próximo da pergunta (busca semântica restrita aos artigos daquela lei)."""
        da_lei = {cid: ref for cid, ref in self._leis() if _numero_lei(_partes(ref)[0]) == str(numero)}
        if not da_lei:
            return None
        linha = self.r.conexao.execute(
            f"SELECT id {EM_USO} AND id = ANY(%s) ORDER BY embedding <=> %s, id LIMIT 1",
            (list(da_lei), self.r.vetor(pergunta))).fetchone()
        if not linha:
            return None
        ref = da_lei[linha[0]]
        return self._unidade_lei(linha[0], _caminho_lei(_partes(ref)[0]))

    def precedente(self, tipo, numero):
        """Precedente pelo número; só quando há exatamente um (número ambíguo ou inexistente → None)."""
        tipo_fonte, tipo_meta = TIPOS_PRECEDENTE[tipo]
        # Sem \b: no Postgres ele é backspace (a fronteira lá é \y). Estes padrões valem igual no Postgres e no Python.
        padrao = rf"^S[úu]mula {numero}( |$)" if tipo == "sumula" else rf"(^|\D){numero}(\D|$)"
        ids = [linha[0] for linha in self.r.conexao.execute(
            f"SELECT id {EM_USO} AND tipo_fonte = %s AND referencia ~* %s", (tipo_fonte, padrao)).fetchall()]
        if len(ids) != 1:
            return None
        return self._unidade(ids[0], "precedentes", lambda ref: dict(nome_citacao=ref, tipo=tipo_meta, situacao="vigente"))
