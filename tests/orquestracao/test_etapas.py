"""A orquestração não pode divergir do pipeline: confere as DAGs sem instalar o Airflow."""
import ast
import importlib.util
from pathlib import Path

import yaml

from orquestracao import etapas

RAIZ = Path(__file__).resolve().parents[2]
DAGS = RAIZ / "orquestracao" / "dags"


def test_estagios_da_dag_sao_os_do_dvc_yaml_em_ordem_compativel():
    estagios = yaml.safe_load((RAIZ / "dvc.yaml").read_text(encoding="utf-8"))["stages"]
    assert set(etapas.ESTAGIOS_DVC) == set(estagios)
    # nenhum estágio vem antes de um relatório de que ele depende
    produz = {}
    for nome, e in estagios.items():
        for saida in e.get("outs", []) + e.get("metrics", []):
            produz[next(iter(saida)) if isinstance(saida, dict) else saida] = nome
    posicao = {n: i for i, n in enumerate(etapas.ESTAGIOS_DVC)}
    for nome, e in estagios.items():
        for dep in e.get("deps", []):
            if dep in produz:
                assert posicao[produz[dep]] < posicao[nome], f"{nome} roda antes de {produz[dep]}"


def test_comandos_chamam_modulos_que_existem():
    for cmd in (etapas.BAIXAR_LOTE, etapas.DERIVA, etapas.APRENDIZADO_ATIVO, etapas.LIMPAR_ARMAZENAMENTO):
        modulo = cmd.split("-m ", 1)[1].split()[0]
        assert importlib.util.find_spec(modulo) is not None, modulo


def test_toda_dag_tem_id_unico_e_nao_faz_catchup():
    ids = []
    for arq in DAGS.glob("*.py"):
        arvore = ast.parse(arq.read_text(encoding="utf-8"))
        for no in ast.walk(arvore):
            if isinstance(no, ast.Call) and getattr(no.func, "id", "") == "DAG":
                kw = {k.arg: k.value for k in no.keywords}
                ids.append(kw["dag_id"].value)
                assert kw["catchup"].value is False, arq.name
                assert "schedule" in kw and "start_date" in kw, arq.name
    assert len(ids) == len(set(ids)) == 5


def test_avaliar_monta_o_comando_com_cache():
    cmd = etapas.avaliar("v36", "demo", "/p")
    assert cmd.startswith(f"cd {etapas.RAIZ} && {etapas.BIN}/python -m avaliacao.rodar_avaliacao")
    assert "--motor v36 --conjunto demo --saida /p/v36-demo.json" in cmd and "--cache " in cmd


def test_pasta_execucao_isola_cada_run():
    a = etapas.pasta_execucao("lexai_motor", "manual__2026-12-07T10:00:00+00:00")
    assert a.startswith(f"{etapas.RAIZ}/dados/output/airflow/lexai_motor/") and ":" not in a and "+" not in a
    assert a != etapas.pasta_execucao("lexai_motor", "manual__2026-12-07T11:00:00+00:00")


def test_portao_le_os_quatro_resultados():
    cmd = etapas.PORTAO_MOTORES("/p")
    for m in ("agentes", "v36"):
        for c in ("regressao", "demo"):
            assert f"--resultado {m}=/p/{m}-{c}.json" in cmd
    assert "--saida /p/decisao.json" in cmd


def test_todo_comando_novo_roda_modulo_que_existe_no_projeto():
    cmds = [etapas.INGERIR_CORPUS("/p/ingestao.json"), etapas.PROMOVER_CORPUS("{{ ti.xcom_pull() }}", "Laysa"),
            etapas.avaliar("agentes", "regressao", "/p"), etapas.PORTAO_MOTORES("/p"), etapas.REGISTRAR_MOTOR("/p"),
            etapas.PROMOVER_MOTOR("/p", "Felipe"), etapas.SMOKE, etapas.ROLLBACK_MOTOR("smoke falhou", "/p")]
    for cmd in cmds:
        assert f"cd {etapas.RAIZ} && " in cmd
        for modulo in [p.split()[0] for p in cmd.split(f"{etapas.BIN}/python -m ")[1:]]:
            assert importlib.util.find_spec(modulo) is not None, modulo


def test_valores_livres_vao_entre_aspas():
    assert "--motivo 'smoke; rm -rf /'" in etapas.ROLLBACK_MOTOR("smoke; rm -rf /", "/p")
    assert "--por 'Felipe Matheus'" in etapas.PROMOVER_MOTOR("/p", "Felipe Matheus")


def test_env_das_tarefas_vem_de_connections_e_variables():
    assert etapas.ENV_TAREFAS["MLFLOW_TRACKING_URI"] == "{{ conn.lexai_mlflow.host }}"
    assert etapas.ENV_TAREFAS["LEXAI_SMOKE_SENHA"] == "{{ var.value.lexai_smoke_senha }}"
    assert all(v.startswith("{{") for v in etapas.ENV_TAREFAS.values())
    assert etapas.ASSET_CORPUS == "lexai://corpus_juridico/em_uso" and etapas.ASSET_PROMPTS == "lexai://prompts"


def test_pasta_jinja_e_a_mesma_da_funcao():
    jinja2 = __import__("pytest").importorskip("jinja2")
    run_id = "manual__2026-12-07T10:00:00.123+00:00"
    renderizada = jinja2.Template(etapas.pasta_jinja("lexai_motor")).render(run_id=run_id)
    assert renderizada == etapas.pasta_execucao("lexai_motor", run_id)


def test_promover_corpus_com_xcom_renderiza():
    jinja2 = __import__("pytest").importorskip("jinja2")

    class TI:
        def xcom_pull(self, task_ids, key):
            return {("regressao_ok", "versao"): "corpus@2026-12-07"}[(task_ids, key)]

    cmd = jinja2.Template(etapas.PROMOVER_CORPUS(etapas.XCOM_VERSAO_CORPUS, "Curadoria (Airflow)")).render(ti=TI())
    assert "promover 'corpus@2026-12-07' --aprovado-por 'Curadoria (Airflow)'" in cmd


def test_rollback_do_dag_so_desfaz_a_versao_desta_execucao():
    cmd = etapas.ROLLBACK_MOTOR("smoke falhou", "/p")
    assert "/p/motor_registrado.json" in cmd and "--se-em-uso" in cmd and "--rollback" in cmd


def test_idade_modelos_aceita_o_codigo_2_de_alerta():
    assert "-m treino.idade_modelos" in etapas.IDADE_MODELOS and "[ $codigo -eq 2 ]" in etapas.IDADE_MODELOS
