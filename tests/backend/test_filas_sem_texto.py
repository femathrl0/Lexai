"""O RQ registra a descrição da tarefa no log ("perguntas: responder_pergunta(pergunta='...')"): ela não pode levar
a pergunta nem o caminho do arquivo (LGPD: log sem texto da pessoa)."""
import fakeredis
from rq import Queue

from backend.filas import enfileirar_documento, enfileirar_pergunta
from worker.filas import DOCUMENTOS, PERGUNTAS

PERGUNTA = "Meu CPF é 123.456.789-09, posso recorrer?"


def test_descricao_da_pergunta_nao_leva_o_texto():
    redis = fakeredis.FakeRedis()
    tarefa = enfileirar_pergunta(redis, "u1", PERGUNTA, documento_id=None)
    job = Queue(PERGUNTAS, connection=redis).fetch_job(tarefa)
    assert PERGUNTA not in job.description and "123.456" not in job.description
    assert tarefa in job.description
    assert job.kwargs["pergunta"] == PERGUNTA  # o worker continua recebendo a pergunta


def test_descricao_do_documento_nao_leva_o_caminho():
    redis = fakeredis.FakeRedis()
    tarefa = enfileirar_documento(redis, "u1", "minio://entrada/abc.pdf", guardar=False)
    job = Queue(DOCUMENTOS, connection=redis).fetch_job(tarefa)
    assert "abc.pdf" not in job.description and tarefa in job.description
