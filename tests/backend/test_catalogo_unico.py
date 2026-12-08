"""#127: a API e o worker usam as mesmas fases, frases e referências jurídicas."""
from fastapi.testclient import TestClient

from backend.main import app
from comum import catalogo as comum
from contratos import Classificacao, ResultadoPedido
from worker.evidencia import catalogo as worker


def test_fases_api_preservam_textos_fase_e_fontes_do_worker():
    resposta = TestClient(app).get("/catalogo/fases")
    assert resposta.status_code == 200
    dados = resposta.json()
    fases, _ = worker.carregar()
    assert worker.carregar is comum.carregar
    assert dados["versao"] == fases["versao"]
    assert dados["aprovado"] == fases["aprovado"]
    por_tipo = {fase["id"]: fase for fase in dados["fases"]}
    assert set(por_tipo) == set(fases["tipos"])
    for tipo, esperado in fases["tipos"].items():
        fase = por_tipo[tipo]
        assert fase["fase"] == esperado["fase"]
        assert fase["passos"] == esperado["passos"]
        assert fase["proximos_passos_possiveis"] == [p["texto"] for p in esperado["passos"]]
        classificacao = Classificacao(tarefa_id="t", tipo_documento=tipo, confianca_tipo=1,
                                     fase=None, confianca_fase=0)
        assert [(p["texto"], p["fonte"]) for p in fase["passos"]] == worker.itens(classificacao)


def test_checklists_api_preservam_textos_e_fontes_do_worker():
    resposta = TestClient(app).get("/catalogo/checklists")
    assert resposta.status_code == 200
    dados = resposta.json()
    _, esperado = worker.carregar()
    assert dados["versao"] == esperado["versao"]
    assert dados["aprovado"] == esperado["aprovado"]
    por_id = {item["id"]: item for item in dados["por_pedido"]}
    assert set(por_id) == {p["id"] for p in esperado["pedidos"]}
    for item in esperado["pedidos"]:
        recebido = por_id[item["id"]]
        assert recebido["itens"] == [item["texto"]]
        assert recebido["fonte"] == item["fonte"]
        assert recebido["termos"] == item["termos"]


def test_horas_extras_na_tela_e_no_worker_tem_mesma_referencia():
    itens = TestClient(app).get("/catalogo/checklists").json()["por_pedido"]
    esperado = next(item for item in itens if item["id"] == "horas_extras")
    classificacao = Classificacao(tarefa_id="t", tipo_documento=None, confianca_tipo=0,
                                 fase=None, confianca_fase=0,
                                 pedidos=[ResultadoPedido(pedido="horas extras", resultado="procedente", confianca=1)])
    assert (esperado["itens"][0], esperado["fonte"]) in worker.itens(classificacao)


def test_resposta_api_nao_muda_o_catalogo_compartilhado():
    resposta = comum.fases_api()
    resposta["fases"][0]["passos"][0]["fonte"]["clt"] = "alterado"
    fases, _ = worker.carregar()
    assert fases["tipos"]["sentenca"]["passos"][0]["fonte"] == {"clt": "897-A"}


def test_leitores_legados_usam_os_mesmos_adaptadores():
    from worker.evidencia.catalogos import carregar_catalogo_fases, carregar_checklists_provas

    assert carregar_catalogo_fases() == comum.fases_api()
    assert carregar_checklists_provas() == comum.checklists_api()


def test_leitor_legado_preserva_raiz_customizada(tmp_path):
    from worker.evidencia.catalogos import carregar_catalogo_fases, carregar_checklists_provas

    pasta = tmp_path / "catalogo"
    pasta.mkdir()
    (pasta / "fases.yml").write_text("versao: teste\naprovado: false\ntipos: {}\n", encoding="utf-8")
    (pasta / "checklists.yml").write_text("versao: teste\naprovado: false\npedidos: []\n", encoding="utf-8")
    assert carregar_catalogo_fases(tmp_path) == {"versao": "teste", "aprovado": False, "fases": []}
    assert carregar_checklists_provas(tmp_path) == {"versao": "teste", "aprovado": False, "por_pedido": []}
