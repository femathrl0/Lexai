"""Os dois motores de resposta atrás de uma chave (MVP de 11/12).

- `agentes` (motor B): Triagem → Pesquisa → Análise → Comunicação → Validação (`worker/evidencia/agentes/`).
- `v36` (motor A): o motor v3.6 da Laysa (`worker/evidencia/servico.py`, `executar_pergunta_streaming`).

Qual responde é decidido no registro, não no código: o alias `em-uso` do modelo `lexai-motor` no MLflow aponta para a
versão escolhida pelo portão (`avaliacao/portao_motores.py`) e aprovada pelo Felipe. `resolver_motor` segue esta ordem
e nunca levanta:

1. `LEXAI_MOTOR_FORCAR` — emergência e teste ponta a ponta de cada motor;
2. alias `em-uso` de `lexai-motor` no MLflow (tag `motor` da versão);
3. `worker/modelos/em_uso.yml` (entrada `lexai-motor`), quando o MLflow não está no ar;
4. `LEXAI_MOTOR` do `.env`;
5. `agentes`.

Valor fora de `MOTORES` é ignorado com aviso no log, e a resolução passa para a fonte seguinte.
"""
from __future__ import annotations

import logging
import os
import time
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from contratos import Versoes
from contratos.agentes import DocumentoAnalisado
from worker.modelos.rastro import Etapa, etapas_motor_a, etapas_motor_b

MOTORES = ("agentes", "v36")
MODELO_MOTOR = "lexai-motor"
PADRAO = "agentes"

log = logging.getLogger("worker.motores")


@dataclass(frozen=True)
class MotorEscolhido:
    nome: str
    versao: str
    origem: str  # forcado | mlflow | fixado | env | padrao


def _valido(nome: str | None, origem: str) -> bool:
    if nome is None:
        return False
    if nome not in MOTORES:
        log.warning("motor desconhecido ignorado", extra={"motor": nome, "origem": origem})
        return False
    return True


def _do_mlflow(cliente) -> MotorEscolhido | None:
    if cliente is None:
        return None
    try:
        from worker.modelos.registro import ALIAS_EM_USO

        mv = cliente.get_model_version_by_alias(MODELO_MOTOR, ALIAS_EM_USO)
    except Exception:  # noqa: BLE001 - sem registro ou sem alias: fonte seguinte
        return None
    nome = (mv.tags or {}).get("motor")
    return MotorEscolhido(nome, str(mv.version), "mlflow") if _valido(nome, "mlflow") else None


def resolver_motor(cliente=None, fixados: dict | None = None, env: Mapping[str, str] = os.environ) -> MotorEscolhido:
    forcado = env.get("LEXAI_MOTOR_FORCAR")
    if forcado and _valido(forcado, "forcado"):
        return MotorEscolhido(forcado, "-", "forcado")
    if cliente is None and fixados is None:  # caminho do worker: consulta o MLflow do .env (health check de 3 s)
        from worker.modelos.registro import _cliente_mlflow

        cliente = _cliente_mlflow(env.get("MLFLOW_TRACKING_URI"))
    escolhido = _do_mlflow(cliente)
    if escolhido is not None:
        return escolhido
    if fixados is None:
        from worker.modelos.registro import FIXADOS

        fixados = FIXADOS
    cfg = fixados.get(MODELO_MOTOR) or {}
    if _valido(cfg.get("motor"), "fixado"):
        return MotorEscolhido(cfg["motor"], str(cfg.get("versao", "-")), "fixado")
    do_env = env.get("LEXAI_MOTOR")
    if do_env and _valido(do_env, "env"):
        return MotorEscolhido(do_env, "-", "env")
    return MotorEscolhido(PADRAO, "-", "padrao")


# --- os motores ---

class Motor(Protocol):
    nome: str
    versao: str
    publicar: Callable[[Any], None]

    def responder(self, pergunta: str, tarefa_id: str | None = None,
                  documento: DocumentoAnalisado | None = None) -> Any: ...

    def etapas(self, resultado: Any) -> list[Etapa]: ...


class MotorAgentes:
    """Motor B: delega ao Orquestrador dos agentes."""

    nome = "agentes"

    def __init__(self, orq, versao: str = "agentes"):
        self.orq = orq
        self.versao = versao

    @property
    def publicar(self) -> Callable[[Any], None]:
        return self.orq.publicar

    @publicar.setter
    def publicar(self, f: Callable[[Any], None]) -> None:
        self.orq.publicar = f

    def responder(self, pergunta: str, tarefa_id: str | None = None, documento: DocumentoAnalisado | None = None):
        return self.orq.responder(pergunta, tarefa_id=tarefa_id, documento=documento)

    def etapas(self, resultado) -> list[Etapa]:
        return etapas_motor_b(resultado.para_registro())


@dataclass
class ResultadoV36:
    estado: Any  # EstadoTarefa só com a mensagem da Triagem (sem a pergunta crua no registro)
    reg: dict | None  # o registro do Servico.responder; None quando a Triagem recusou


class MotorV36:
    """Motor A: a nossa Triagem (máscara de dados pessoais e recusas) e depois o v3.6 da Laysa.

    O v3.6 entra só por injeção (serviço, verificador e `publicar`), sem editar as peças congeladas. O registro de cada
    pergunta (`Servico.registrar`) é recolhido para o rastro, e o registrador original continua sendo chamado.
    """

    nome = "v36"

    def __init__(self, servico, verificador, triagem, versao: str = "v3.6", limiar_sustenta: float = 0.55):
        self.servico, self.verificador, self.triagem = servico, verificador, triagem
        self.versao, self.limiar_sustenta = versao, limiar_sustenta
        self.publicar: Callable[[Any], None] = lambda e: None

    def _versoes(self) -> Versoes:
        return Versoes(modelos={"servico": self.versao}, motor=self.nome)

    def responder(self, pergunta: str, tarefa_id: str | None = None,
                  documento: DocumentoAnalisado | None = None) -> ResultadoV36:
        from contratos import Aviso, Concluido
        from contratos.agentes import EstadoTarefa
        from worker.evidencia.agentes.orquestrador import categoria_da_triagem
        from worker.evidencia.pipeline import executar_pergunta_streaming

        estado = EstadoTarefa(tarefa_id=tarefa_id or uuid.uuid4().hex[:12], pergunta=pergunta, documento=documento)
        t0 = time.perf_counter()
        saida = self.triagem.executar(estado)
        estado.rastro.registrar("triagem", "orquestrador", saida.tipo, saida.resumo, dados=saida.dados,
                                ms=round((time.perf_counter() - t0) * 1000, 1))
        decisao = estado.triagem
        if not decisao.segue_para_busca:
            self.publicar(Aviso(categoria=categoria_da_triagem(decisao), texto=decisao.resposta_fixa or ""))
            if decisao.encaminhamento:
                self.publicar(Aviso(categoria="ajuda", texto=decisao.encaminhamento))
            self.publicar(Concluido(versoes=self._versoes()))
            return ResultadoV36(estado, None)

        def publicar(evento: Any) -> None:
            # Casos graves: os canais de ajuda entram logo antes do fim da resposta da v3.6.
            if decisao.encaminhamento and isinstance(evento, Concluido):
                self.publicar(Aviso(categoria="ajuda", texto=decisao.encaminhamento))
            self.publicar(evento)

        coletados: list[dict] = []
        original = getattr(self.servico, "registrar", None)

        def coletar(reg: dict) -> None:
            coletados.append(reg)
            if original:
                original(reg)

        self.servico.registrar = coletar
        try:
            executar_pergunta_streaming(estado.tarefa_id, decisao.pergunta_sanitizada, servico=self.servico,
                                        verificador=self.verificador, publicar_evento=publicar,
                                        limiar_sustenta=self.limiar_sustenta, versoes_base=self._versoes(),
                                        trechos_extras=documento.trechos if documento else None)
        finally:
            self.servico.registrar = original
        return ResultadoV36(estado, coletados[-1] if coletados else None)

    def etapas(self, resultado: ResultadoV36) -> list[Etapa]:
        triagem = etapas_motor_b(resultado.estado.para_registro())
        return triagem + (etapas_motor_a(resultado.reg) if resultado.reg else [])


def montar_motor(escolha: MotorEscolhido) -> Motor:
    """Caminho pesado (banco e modelos): só o worker e o avaliador no M4 ou no servidor passam por aqui."""
    if escolha.nome == "agentes":
        from worker.evidencia.agentes.montagem import montar

        return MotorAgentes(montar(os.getenv("BUSCADOR", "local")), versao=escolha.versao)
    return _montar_v36(escolha)


def _montar_v36(escolha: MotorEscolhido) -> MotorV36:  # pragma: no cover - exige Postgres, modelos e LLM

    from worker.evidencia import explicador as ger
    from worker.evidencia.agentes.triagem import AgenteTriagem
    from worker.evidencia.busca_ferramenta import ExecutorFerramentas
    from worker.evidencia.clientes_llm import ClienteOllama, ClienteOpenAI
    from worker.evidencia.complementar_corpus_unico import BuscaComplementarCorpusUnico
    from worker.evidencia.corpus_unico import RecuperadorCorpusUnico
    from worker.evidencia.recuperador import Configuracao
    from worker.evidencia.servico import Servico, montar_pedido_ferramentas
    from worker.evidencia.verificador_v36 import VerificadorNLI
    from worker.modelos.registro import em_uso

    modelos = em_uso()
    if os.getenv("LLM_BACKEND") == "api":  # só texto mascarado chega aqui (a Triagem roda antes, em MotorV36)
        principal = ClienteOpenAI(os.environ["LLM_API_MODELO"], os.environ["LLM_API_URL"], os.environ["LLM_API_CHAVE"])
        fallback = None
    else:
        principal = ClienteOllama(os.getenv("LLM_MODELO", ger.MODELO_GERACAO))
        nome_fallback = os.getenv("LEXAI_V36_FALLBACK", ger.MODELO_FALLBACK)
        fallback = None if nome_fallback == "nenhum" else ClienteOllama(nome_fallback)
    from sentence_transformers import CrossEncoder, SentenceTransformer

    emb, rr = modelos["embeddings"], modelos["reranker"]
    conexao = conectar_corpus(os.environ["DATABASE_URL"])
    rec = RecuperadorCorpusUnico(conexao, encoder=SentenceTransformer(emb.repo, revision=emb.revisao),
                                 reranker=CrossEncoder(rr.repo, revision=rr.revisao))
    config = Configuracao()
    # 2ª passada e ferramenta leem corpus_juridico em uso, não as tabelas antigas lex_* (injeção, sem editar o v3.6)
    complementar = BuscaComplementarCorpusUnico(rec)
    from worker.evidencia import cache_semantico

    rec_pedido = rec  # cache semântico só na montagem do pedido e só nas perguntas sobre a lei (pipelines)
    if cache_semantico.ligado():
        rec_pedido = cache_semantico.RecuperadorComCache(
            rec, versao_base=lambda: conexao.execute(
                "SELECT versao FROM corpus_juridico WHERE estado = 'em_uso' LIMIT 1").fetchone(),
            modelos=(emb.repo, emb.revisao, rr.repo, rr.revisao))
    servico = Servico(principal, lambda pergunta, hoje: montar_pedido_ferramentas(pergunta, rec_pedido, config, hoje),
                      fallback=fallback, busca_complementar=complementar,
                      executor=ExecutorFerramentas(rec, config, busca_complementar=complementar))
    nli = modelos["verificador_nli"]
    return MotorV36(servico, VerificadorNLI(nli.repo), AgenteTriagem(), versao=f"v3.6@{escolha.versao}",
                    limiar_sustenta=nli.limiar("sustenta", 0.55))


def conectar_corpus(database_url: str):
    """Conexão do v3.6 ao corpus, com o tipo `vector` do pgvector registrado (a busca passa o vetor como ndarray)."""
    import psycopg
    from pgvector.psycopg import register_vector

    conexao = psycopg.connect(url_psycopg(database_url), autocommit=True)
    register_vector(conexao)
    return conexao


def url_psycopg(database_url: str) -> str:
    """O `DATABASE_URL` é do SQLAlchemy (`postgresql+psycopg://`); o psycopg puro só aceita `postgresql://`."""
    return database_url.replace("postgresql+psycopg://", "postgresql://", 1)


def main() -> None:
    """`python -m worker.motores`: o motor em uso agora (a última linha), para o DAG lexai_motor."""
    escolha = resolver_motor()
    print(f"motor em uso: {escolha.nome} (versão {escolha.versao}, origem {escolha.origem})")
    print(escolha.nome)


if __name__ == "__main__":
    main()
