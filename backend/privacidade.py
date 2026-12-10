"""Limpeza por tarefa: banco, cache (trechos do documento e cache semântico da busca), fila e cópia de entrada."""
from pathlib import Path

from rq.exceptions import InvalidJobOperation, NoSuchJobError
from rq.job import Job

from comum import cache_semantico
from comum.log import registrador

from . import banco
from .config import config

log = registrador(__name__)


def apagar_entrada(referencia):
    if not referencia:
        return
    if referencia.startswith("minio://"):
        from minio import Minio

        bucket, chave = referencia.removeprefix("minio://").split("/", 1)
        Minio(config.minio_endpoint, access_key=config.minio_root_user,
              secret_key=config.minio_root_password, secure=config.minio_seguro).remove_object(bucket, chave)
    else:
        Path(referencia).unlink(missing_ok=True)


def limpar_cache_usuario(redis, usuario):
    # Inclui cache antigo que já não tenha uma linha correspondente no PostgreSQL.
    for chave in redis.scan_iter(match=f"trechos_usuario:{usuario}:*"):
        texto = chave.decode() if isinstance(chave, bytes) else chave
        tarefa = texto.rsplit(":", 1)[-1]
        redis.set(f"apagada:{tarefa}", "1", ex=86400)
        redis.delete(chave)
    # Entradas do cache semântico criadas pelas perguntas desta pessoa (só fontes jurídicas, mas nascem da pergunta).
    cache_semantico.apagar_dono(redis, usuario)


def remover_job(redis, tarefa):
    from rq.command import send_stop_job_command

    try:
        job = Job.fetch(tarefa, connection=redis)
        status = job.get_status()
        if status == "started":
            send_stop_job_command(redis, tarefa)
        if status != "canceled":
            job.cancel()
        job.delete()
    except NoSuchJobError:
        return
    except InvalidJobOperation:
        # Outro processo pode ter cancelado ou removido o job entre fetch e cancel.
        if Job.exists(tarefa, connection=redis):
            if not job.is_canceled:
                raise
            job.delete()


def limpar_tarefas(conn, *, sessao_id=None, conta_id=None):
    """Na transação do chamador, registrar o trabalho externo junto com a exclusão SQL."""
    if conta_id:
        filtro, params = "conta_id = %s::uuid", (conta_id,)
    elif sessao_id:
        filtro, params = "sessao_id = %s::uuid AND original_chave IS NULL", (sessao_id,)
    else:
        filtro, params = "expira_em <= now()", ()
    rows = conn.execute(
        f"SELECT id, conta_id::text, sessao_id::text, entrada_ref, original_chave "
        f"FROM tarefas WHERE {filtro} ORDER BY id FOR UPDATE", params
    ).fetchall()
    ids = []
    for tarefa, dono, sessao, entrada, original in rows:
        dono = dono or (banco.dono_visitante(sessao) if sessao else "anonimo")
        ids.append(conn.execute(
            "INSERT INTO limpezas_pendentes (tarefa_id, dono, entrada_ref, original_chave) "
            "VALUES (%s, %s, %s, %s) RETURNING id", (tarefa, dono, entrada, original)
        ).fetchone()[0])
        conn.execute("DELETE FROM consentimentos WHERE tarefa_id = %s", (tarefa,))
        conn.execute("DELETE FROM tarefas WHERE id = %s", (tarefa,))
    if conta_id:
        # A conta pode ter objetos ou entradas de cache sem tarefa correspondente.
        ids.append(conn.execute(
            "INSERT INTO limpezas_pendentes (dono, limpar_prefixo) VALUES (%s, %s) RETURNING id",
            (conta_id, bool(config.minio_endpoint))
        ).fetchone()[0])
    return ids


def _executar(redis, obter_armazenamento, tarefa, dono, entrada, original, limpar_prefixo):
    if tarefa:
        redis.set(f"apagada:{tarefa}", "1", ex=86400)
        remover_job(redis, tarefa)
        redis.delete(f"trechos_usuario:{dono}:{tarefa}", f"seq:{tarefa}",
                     f"lexai:metricas:tarefa:{tarefa}", f"privacidade:{tarefa}")
        cache_semantico.apagar_tarefa(redis, tarefa, dono)
        apagar_entrada(entrada)
    else:
        limpar_cache_usuario(redis, dono)
    if not (original or limpar_prefixo):
        return 0
    arm = obter_armazenamento()
    if arm is None:
        raise RuntimeError("Armazenamento indisponível para excluir original.")
    if limpar_prefixo:
        return arm.apagar_usuario(dono)
    arm.cliente.remove_object(arm.bucket, original)
    return 1


def processar_pendencias(conn, redis, obter_armazenamento, ids=None):
    """Somente após o commit. Cada falha preserva a referência para o próximo expurgo."""
    if ids is None:
        ids = [r[0] for r in conn.execute("SELECT id FROM limpezas_pendentes ORDER BY id").fetchall()]
    removidos = 0
    pendente = False
    for item in ids:
        try:
            with conn.transaction():
                row = conn.execute(
                    "SELECT tarefa_id, dono, entrada_ref, original_chave, limpar_prefixo "
                    "FROM limpezas_pendentes WHERE id = %s FOR UPDATE SKIP LOCKED", (item,)
                ).fetchone()
                if not row:
                    # Outra instância pode estar processando a referência neste momento.
                    if conn.execute("SELECT 1 FROM limpezas_pendentes WHERE id = %s", (item,)).fetchone():
                        pendente = True
                    continue
                quantidade = _executar(redis, obter_armazenamento, *row)
                conn.execute("DELETE FROM limpezas_pendentes WHERE id = %s", (item,))
            removidos += quantidade
        except Exception as exc:
            pendente = True
            log.warning("limpeza externa pendente", extra={"erro": type(exc).__name__, "pendencia": item})
    return {"originais_removidos": removidos, "limpeza_pendente": pendente}
