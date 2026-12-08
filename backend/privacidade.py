"""Limpeza por tarefa: banco, cache, fila e cópia de entrada."""
from pathlib import Path

from rq.exceptions import NoSuchJobError
from rq.job import Job

from .config import config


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


def limpar_tarefas(conn, redis, *, sessao_id=None, conta_id=None, armazenamento=None):
    if conta_id:
        filtro, params = "conta_id = %s::uuid", (conta_id,)
    elif sessao_id:
        filtro, params = "sessao_id = %s::uuid AND original_chave IS NULL", (sessao_id,)
    else:
        filtro, params = "expira_em <= now()", ()
    with conn.transaction():
        rows = conn.execute(
            f"SELECT id, conta_id::text, sessao_id::text, entrada_ref, original_chave "
            f"FROM tarefas WHERE {filtro} FOR UPDATE", params
        ).fetchall()
        for tarefa, dono, sessao, entrada, original in rows:
            # Trabalhadores em execução não podem recriar cache depois da exclusão.
            redis.set(f"apagada:{tarefa}", "1", ex=86400)
            try:
                job = Job.fetch(tarefa, connection=redis)
                if job.get_status() == "started":
                    from rq.command import send_stop_job_command

                    send_stop_job_command(redis, tarefa)
                job.cancel()
                job.delete()
            except NoSuchJobError:
                pass
            redis.delete(f"trechos_usuario:{dono or 'visitante:' + str(sessao)}:{tarefa}",
                         f"seq:{tarefa}", f"lexai:metricas:tarefa:{tarefa}", f"privacidade:{tarefa}")
            apagar_entrada(entrada)
            if original:
                if armazenamento is None:
                    raise RuntimeError("Armazenamento indisponível para excluir original.")
                armazenamento.cliente.remove_object(armazenamento.bucket, original)
            conn.execute("DELETE FROM consentimentos WHERE tarefa_id = %s", (tarefa,))
            conn.execute("DELETE FROM tarefas WHERE id = %s", (tarefa,))
    return {"tarefas_removidas": len(rows), "originais_removidos": sum(bool(row[4]) for row in rows)}
