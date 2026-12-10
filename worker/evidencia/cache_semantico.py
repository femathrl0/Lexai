"""Cache semântico da busca jurídica, no Redis que o projeto já usa (filas, sessões, trechos do usuário).

Quando uma pergunta sobre a lei é muito parecida com uma já feita (por qualquer pessoa), a busca não roda de novo: a
Pesquisa (motor `agentes`) ou o v3.6 (motor `v36`) recebe as fontes que a busca entregou naquela vez. Análise,
Comunicação, Validação (NLI) e, no v3.6, escolha, redação e validador continuam rodando: o cache guarda FONTES, nunca
respostas. Sem acerto, a pergunta passa pelo RAG inteiro e as fontes entram no cache.

Acerto, tudo ao mesmo tempo:
  1. cosseno >= `LIMIAR` entre o vetor BGE-M3 da consulta (o mesmo encoder da busca) e o de uma entrada;
  2. mesma `assinatura`: os termos que mudam a norma aplicável coincidem (doméstica × CLT, gestante, intermitente,
     aprendiz, com/sem justa causa, pedido de demissão, números como "6 horas" ou "2 anos"…). "Doméstica tem hora
     extra?" e "Tenho hora extra?" nunca compartilham fontes;
  3. mesma `impressao`: versão do índice, parâmetros da busca e modelos. Promoveu outra versão do corpus, as
     entradas antigas deixam de ser usadas;
  4. entrada dentro da validade (`LEXAI_CACHE_DIAS`) e do prazo da tarefa que a criou.

Só perguntas sobre a lei. O cache só funciona dentro de `para_tarefa(...)`, que o worker abre em
`pipelines.responder_pergunta` apenas quando a pergunta NÃO vem com documento. Pergunta sobre o documento da pessoa,
análise de documento (`processar_documento`), avaliação e CLI rodam sem contexto: a busca é a de sempre e nada é lido
nem gravado. Privacidade: o texto da pergunta não é guardado (só o vetor, a assinatura e as fontes); cada entrada
pertence à tarefa e ao dono que a criaram e some com eles (`comum/cache_semantico.py`, `backend/privacidade.py`).

Liga com `LEXAI_CACHE_SEMANTICO=1` (padrão: desligado).
"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import re
import time
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from redis.exceptions import WatchError

from comum.cache_semantico import chave_dono, chave_entrada, chave_grupo
from comum.log import registrador

LIMIAR = 0.95
VALIDADE_DIAS = 30
MAX_POR_GRUPO = 200
VERSAO_CACHE = 1  # mudar quando o formato guardado mudar

log = registrador("worker.cache_semantico")

# Termos que mudam o regime jurídico ou o resultado; a assinatura é o conjunto dos que aparecem na consulta.
TERMOS = {
    "domestico": r"\bdomestic|\bdiarista|\bbaba\b|\bcuidador",
    "gestante": r"\bgestant|\bgravid|\bgestacao|\bmaternidade|\bparto\b|\baborto",
    "paternidade": r"\bpaternidade|\bpai\b",
    "intermitente": r"\bintermitent",
    "aprendiz": r"\baprendiz",
    "estagio": r"\bestagi",
    "rural": r"\brural|\blavoura|\bcolheita|\bfazenda",
    "temporario": r"\btemporari",
    "terceirizado": r"\bterceiriz",
    "teletrabalho": r"\bteletrabalho|\bhome office|\bremot",
    "motorista": r"\bmotorista|\bcaminhoneir",
    "professor": r"\bprofessor",
    "bancario": r"\bbancari",  # "banco" sozinho pegaria "banco de horas"
    "adolescente": r"\bmenor de idade|\badolescent|\b1[4-7] anos",
    "deficiencia": r"\bdeficien|\bpcd\b",
    "servidor_publico": r"\bservidor publico|\bconcursad|\bestatutari|\bprefeitura",
    "pj": r"\bpj\b|\bpejotiza|\bpessoa juridica|\bmei\b",
    "avulso": r"\bavulso|\bportuari",
    "aposentado": r"\baposentad",
    "experiencia": r"\bexperiencia\b",
    "sem_justa_causa": r"\bsem justa causa",
    "justa_causa": r"(?<!sem )\bjusta causa",
    # "me demiti\b": "me demitir" (ser demitido) não é pedido de demissão
    "pedido_demissao": r"\bpedi (as contas|demissao)|\bpedido de demissao|\bpedir (as contas|demissao)|\bme demiti\b",
    "acordo": r"\bacordo\b|\bcomum acordo",
    "rescisao_indireta": r"\brescisao indireta",
    "acidente": r"\bacident",
    "doenca": r"\bdoen[cç]a|\batestado|\bafastad|\bauxilio",
    "noturno": r"\bnoturn|\bmadrugada|\bde noite",
    "insalubridade": r"\binsalubr",
    "periculosidade": r"\bpericulos",
    "processo": r"\bprocesso|\bacao\b|\baudiencia|\brecurso|\bsentenca|\bjuiz|\bexecucao|\bpenhora",
    "negacao": r"\bnao (tem|tenho|posso|pode|recebi|recebe|pagou|paga|assinou|assinada)\b",
}
_TERMOS = {k: re.compile(v) for k, v in TERMOS.items()}
# Só número com unidade ("6 horas", "2 anos", "40%"): "13º salário" e "décimo terceiro" ficam com a mesma assinatura.
_NUMERO = re.compile(r"\b\d+(?:[.,]\d+)?\s*(?:%|(?:por cento|minutos?|horas?|dias?|semanas?|meses|mes|anos?)\b)")


def ligado() -> bool:
    return os.getenv("LEXAI_CACHE_SEMANTICO") == "1"


def _sem_acento(texto: str) -> str:
    t = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def assinatura(consulta: str) -> str:
    """Termos que mudam a norma aplicável e números da consulta, em texto canônico ('domestico|8 horas')."""
    t = re.sub(r"\s+", " ", _sem_acento(consulta))
    termos = sorted(k for k, rx in _TERMOS.items() if rx.search(t))
    numeros = sorted({re.sub(r"\s+", " ", m.group().strip()).replace(",", ".") for m in _NUMERO.finditer(t)})
    return "|".join(termos + numeros)


def impressao(*partes: Any) -> str:
    """Hash curto da configuração da busca (índice, parâmetros, modelos) e da versão do formato guardado."""
    bruto = json.dumps([VERSAO_CACHE, *partes], sort_keys=True, default=str)
    return hashlib.sha256(bruto.encode("utf-8")).hexdigest()[:16]


# --- contexto: só perguntas sobre a lei, dentro de uma tarefa ---------------------------------------------------
@dataclass
class Contexto:
    redis: Any
    tarefa_id: str
    dono: str
    limiar: float = LIMIAR
    validade_s: int = VALIDADE_DIAS * 86400
    buscas: list[dict] = field(default_factory=list)  # o que aconteceu em cada busca (para o log, sem texto)


_CONTEXTO: ContextVar[Contexto | None] = ContextVar("cache_semantico", default=None)


@contextmanager
def para_tarefa(redis, tarefa_id: str, dono: str) -> Iterator[Contexto | None]:
    """Liga o cache para as buscas desta tarefa (só a pergunta sem documento passa por aqui). Desligado pela variável
    de ambiente, não faz nada."""
    if not ligado() or redis is None or not tarefa_id or not dono:
        yield None
        return
    ctx = Contexto(redis, tarefa_id, dono, limiar=float(os.getenv("LEXAI_CACHE_LIMIAR") or LIMIAR),
                   validade_s=int(float(os.getenv("LEXAI_CACHE_DIAS") or VALIDADE_DIAS) * 86400))
    marca = _CONTEXTO.set(ctx)
    try:
        yield ctx
    finally:
        _CONTEXTO.reset(marca)
        if ctx.buscas:
            log.info("cache semântico", extra={"tarefa": tarefa_id, "buscas": len(ctx.buscas),
                                               "acertos": sum(b["acerto"] for b in ctx.buscas),
                                               "similaridade": max((b["similaridade"] or 0) for b in ctx.buscas)})


def contexto_atual() -> Contexto | None:
    return _CONTEXTO.get()


# --- leitura e escrita -------------------------------------------------------------------------------------------
def _hash_assinatura(a: str) -> str:
    return hashlib.sha256(a.encode("utf-8")).hexdigest()[:16]


def procurar(ctx: Contexto, vetor, assinatura_: str, impressao_: str) -> tuple[Any | None, dict]:
    """(valor guardado, info) da entrada mais parecida do grupo, se passar no limiar; senão (None, info)."""
    r, grupo = ctx.redis, chave_grupo(impressao_, _hash_assinatura(assinatura_))
    entradas = r.zrangebyscore(grupo, time.time() - ctx.validade_s, "+inf")
    if not entradas:
        return None, dict(acerto=False, similaridade=None, candidatas=0)
    with r.pipeline() as pipe:
        for e in entradas:
            pipe.hmget(e, "vetor", "valor")
        lidas = pipe.execute()
    vivas = [(e, v, val) for e, (v, val) in zip(entradas, lidas, strict=True) if v is not None and val is not None]
    mortas = [e for e, (v, _) in zip(entradas, lidas, strict=True) if v is None]
    if mortas:  # a entrada expirou ou foi apagada pela limpeza de privacidade
        r.zrem(grupo, *mortas)
    if not vivas:
        return None, dict(acerto=False, similaridade=None, candidatas=0)
    matriz = np.stack([np.frombuffer(v, dtype=np.float32) for _, v, _ in vivas])
    sims = matriz @ np.asarray(vetor, dtype=np.float32)
    i = int(np.argmax(sims))
    info = dict(acerto=bool(sims[i] >= ctx.limiar), similaridade=round(float(sims[i]), 4), candidatas=len(vivas))
    return (json.loads(vivas[i][2]) if info["acerto"] else None), info


def guardar(ctx: Contexto, vetor, assinatura_: str, impressao_: str, valor: Any) -> bool:
    """Grava a entrada desta tarefa. Como `trechos_usuario.gravar`: não grava se a tarefa já foi apagada e nunca
    passa do prazo de privacidade da tarefa."""
    r = ctx.redis
    # Uma entrada por busca: a Validação pode pedir nova busca (consulta reformulada) na mesma tarefa, e a 2ª não
    # pode sobrescrever a 1ª, que continua no grupo da sua assinatura.
    entrada = chave_entrada(ctx.tarefa_id, f"{impressao_[:8]}:{len(ctx.buscas)}")
    grupo = chave_grupo(impressao_, _hash_assinatura(assinatura_))
    while True:
        try:
            with r.pipeline() as pipe:
                pipe.watch(f"apagada:{ctx.tarefa_id}")
                if pipe.exists(f"apagada:{ctx.tarefa_id}"):
                    return False
                prazo = pipe.get(f"privacidade:{ctx.tarefa_id}")
                ttl = min(ctx.validade_s, int(float(prazo) - time.time())) if prazo else ctx.validade_s
                if ttl <= 0:
                    return False
                agora = time.time()
                pipe.multi()
                pipe.hset(entrada, mapping=dict(vetor=np.asarray(vetor, dtype=np.float32).tobytes(),
                                                valor=json.dumps(valor, ensure_ascii=False, default=str),
                                                grupo=grupo, dono=ctx.dono, criada=str(agora)))
                pipe.expire(entrada, ttl)
                pipe.zadd(grupo, {entrada: agora})
                pipe.expire(grupo, ctx.validade_s)
                pipe.sadd(chave_dono(ctx.dono), entrada)
                pipe.expire(chave_dono(ctx.dono), ctx.validade_s)
                pipe.execute()
                break
        except WatchError:
            continue
    excesso = r.zcard(grupo) - MAX_POR_GRUPO
    if excesso > 0:  # as mais antigas saem do grupo e somem
        antigas = r.zrange(grupo, 0, excesso - 1)
        r.zrem(grupo, *antigas)
        r.delete(*antigas)
    return True


def _consultar(vetorizar: Callable[[str], Any], consulta: str, impressao_: str, buscar: Callable[[], Any],
               para_guardar: Callable[[Any], Any], de_guardado: Callable[[Any], Any]):
    """Caminho comum dos dois adaptadores. Sem contexto (pergunta com documento, análise de documento, avaliação),
    é só a busca de sempre."""
    ctx = contexto_atual()
    if ctx is None:
        return buscar()
    try:
        vetor = vetorizar(consulta)
        a = assinatura(consulta)
        guardado, info = procurar(ctx, vetor, a, impressao_)
    except Exception:  # noqa: BLE001 - Redis fora ou entrada corrompida: a busca de sempre, sem derrubar a resposta
        log.warning("cache semântico indisponível", extra={"tarefa": ctx.tarefa_id})
        return buscar()
    ctx.buscas.append(info)
    if guardado is not None:
        return de_guardado(guardado)
    resultado = buscar()
    try:
        guardar(ctx, vetor, a, impressao_, para_guardar(resultado))
    except Exception:  # noqa: BLE001
        log.warning("cache semântico não gravado", extra={"tarefa": ctx.tarefa_id})
    return resultado


# --- adaptadores: um para cada motor, por injeção (sem editar as peças dos motores) ---------------------------------
def vetorizador(buscador) -> Callable[[str], Any] | None:
    """O encoder BGE-M3 que o próprio buscador usa (BuscadorLocal: `encoder`; BuscadorPgvector: `rec.vetor`)."""
    encoder = getattr(buscador, "encoder", None)
    if encoder is not None:
        return lambda c: encoder.encode([c], normalize_embeddings=True, convert_to_numpy=True)[0].astype("float32")
    rec = getattr(buscador, "rec", None)
    return rec.vetor if rec is not None and hasattr(rec, "vetor") else None


class BuscadorComCache:
    """Motor `agentes`: fica no lugar do buscador da Pesquisa. Os trechos do documento da pessoa nunca passam por
    aqui (a Pesquisa os junta depois da busca) e, em pergunta com documento, nem há contexto de cache."""

    def __init__(self, buscador, vetorizar: Callable[[str], Any] | None = None):
        self._buscador = buscador
        self._vetorizar = vetorizar or vetorizador(buscador)

    def __getattr__(self, nome):
        return getattr(self._buscador, nome)

    def buscar(self, consulta: str, por_fonte: int = 3, **kw):
        from contratos import TrechoEvidencia

        if self._vetorizar is None:
            return self._buscador.buscar(consulta, por_fonte=por_fonte, **kw)
        return _consultar(
            self._vetorizar, consulta, impressao("agentes", self._buscador.versao, por_fonte, sorted(kw.items())),
            lambda: self._buscador.buscar(consulta, por_fonte=por_fonte, **kw),
            lambda trechos: [t.model_dump(mode="json") for t in trechos],
            lambda guardados: [TrechoEvidencia.model_validate(t) for t in guardados])


def _unidade_guardada(u: dict) -> dict:
    """Só o que a montagem do pedido do v3.6 usa (`explicador.fonte_para_prompt`) e a nota do reranker."""
    return dict(fonte=u["fonte"], unidade=u["unidade"], texto=u.get("texto"), metadata=u.get("metadata"),
                escore=u.get("escore"), posicao_chunk=u.get("posicao_chunk"))


class RecuperadorComCache:
    """Motor `v36`: fica no lugar do recuperador só na montagem do pedido (a 2ª passada e a ferramenta usam o
    recuperador direto). `versao_base()`: a versão em uso do `corpus_juridico` (consultada a cada busca)."""

    def __init__(self, recuperador, versao_base: Callable[[], Any] = lambda: None, modelos: Any = None):
        self._rec, self._versao_base, self._modelos = recuperador, versao_base, modelos

    def __getattr__(self, nome):
        return getattr(self._rec, nome)

    def buscar(self, pergunta: str, config=None):
        from .recuperador import Configuracao

        config = config or Configuracao()
        diag = {}

        def buscar():
            entregues, d = self._rec.buscar(pergunta, config)
            diag.update(d)
            return entregues

        unidades = _consultar(
            self._rec.vetor, pergunta,
            impressao("v36", self._versao_base(), dataclasses.asdict(config), self._modelos),
            buscar, lambda entregues: [_unidade_guardada(u) for u in entregues], lambda guardadas: guardadas)
        ctx = contexto_atual()
        ultima = ctx.buscas[-1] if ctx is not None and ctx.buscas else None
        if not diag:  # veio do cache
            diag = dict(segundos=0.0, pergunta_busca=pergunta)
        return unidades, dict(diag, cache=ultima)
