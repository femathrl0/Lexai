"""A limpeza de privacidade apaga o cache semântico junto com a tarefa e com a conta (sem serviços externos)."""
import fakeredis

from backend import privacidade
from comum import cache_semantico as chaves


def _entrada(r, tarefa, dono):
    chave = chaves.chave_entrada(tarefa, "imp")
    grupo = chaves.chave_grupo("imp", "a")
    r.hset(chave, mapping=dict(vetor=b"\x00" * 4, valor="[]", grupo=grupo, dono=dono, criada="0"))
    r.zadd(grupo, {chave: 0})
    r.sadd(chaves.chave_dono(dono), chave)
    return chave, grupo


def test_limpeza_da_tarefa_apaga_o_cache_dela():
    r = fakeredis.FakeRedis()
    mia, grupo = _entrada(r, "t1", "ana")
    outra, _ = _entrada(r, "t2", "ana")
    privacidade._executar(r, lambda: None, "t1", "ana", None, None, False)
    assert not r.exists(mia) and r.exists(outra)
    assert r.zscore(grupo, mia) is None and not r.sismember(chaves.chave_dono("ana"), mia)
    assert r.get("apagada:t1") == b"1"  # e o worker não recria a entrada (guardar vigia esta marca)


def test_apagar_conta_apaga_o_cache_do_dono_e_so_dele():
    r = fakeredis.FakeRedis()
    da_ana, _ = _entrada(r, "t1", "ana")
    do_rafael, _ = _entrada(r, "t2", "rafael")
    privacidade._executar(r, lambda: None, None, "ana", None, None, False)
    assert not r.exists(da_ana) and r.exists(do_rafael)
    assert not r.exists(chaves.chave_dono("ana"))
