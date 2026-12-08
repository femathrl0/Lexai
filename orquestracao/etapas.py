"""O que cada DAG roda — sem importar o Airflow, para o CI do projeto conferir sem instalá-lo.

As tarefas chamam comandos do projeto num ambiente Python separado do Airflow (`LEXAI_PYTHON`, padrão
/opt/lexai-venv/bin), na raiz do repositório (`LEXAI_RAIZ`, padrão /opt/lexai/app). Assim as dependências do
Airflow e as do projeto (torch, mlflow, evidently…) não precisam caber no mesmo ambiente.
"""
from __future__ import annotations

import os
import re
import shlex

RAIZ = os.getenv("LEXAI_RAIZ", "/opt/lexai/app")
BIN = os.getenv("LEXAI_PYTHON", "/opt/lexai-venv/bin")

# Estágios do dvc.yaml na ordem do treino semanal. `dvc repro -s` só refaz o estágio se código, dados ou parâmetros
# mudaram desde o dvc.lock — rodar a DAG sem mudança nenhuma não treina nada.
ESTAGIOS_DVC = (
    "esquemas",
    "teste_congelado",
    "classificador_tipo",
    "segmentador",
    "resultado_pedido",
    "extrator_campos",
    "intencao",
    "ruido_ocr",
    "referencia_deriva",
    "portao_regressao",
    "final",
)


def comando(*args: str) -> str:
    """Linha de shell que roda um módulo do projeto no ambiente do projeto."""
    return f"cd {RAIZ} && {BIN}/python -m {' '.join(args)}"


def repro(estagio: str) -> str:
    return f"cd {RAIZ} && {BIN}/dvc repro --single-item {estagio}"


BAIXAR_LOTE = comando("treino.classificador_tipo", "baixar")
DERIVA = comando("treino.deriva", "relatorio") + "; codigo=$?; [ $codigo -eq 0 ] || [ $codigo -eq 2 ]"  # 2 = alerta
APRENDIZADO_ATIVO = comando("treino.aprendizado_ativo")
IDADE_MODELOS = comando("treino.idade_modelos") + "; codigo=$?; [ $codigo -eq 0 ] || [ $codigo -eq 2 ]"  # 2 = alerta
LIMPAR_ARMAZENAMENTO = comando("worker.manutencao")
RELATORIO_DERIVA = f"{RAIZ}/dados/output/monitoramento/deriva.json"


# --- corpus e motores (DAGs lexai_corpus e lexai_motor) ---

ASSET_CORPUS = "lexai://corpus_juridico/em_uso"
ASSET_PROMPTS = "lexai://prompts"
MOTORES = ("agentes", "v36")
CONJUNTOS_MOTOR = ("regressao", "demo")
CACHE_AVALIACAO = f"{RAIZ}/dados/output/avaliacao/cache"

# O `env` de todo BashOperator (com append_env=True): endereços e segredos vêm das Connections e Variables do Airflow,
# não do ambiente do contêiner (trocam sem rebuild e não ficam na imagem).
ENV_TAREFAS: dict[str, str] = {
    "MLFLOW_TRACKING_URI": "{{ conn.lexai_mlflow.host }}",
    "LEXAI_SMOKE_API": "{{ var.value.lexai_smoke_api }}",
    "LEXAI_SMOKE_USUARIO": "{{ var.value.lexai_smoke_usuario }}",
    "LEXAI_SMOKE_SENHA": "{{ var.value.lexai_smoke_senha }}",
    "LEXAI_MOTOR_DUBLE": "{{ var.value.get('lexai_motor_duble', '0') }}",  # 1 = teste a seco, com os dublês
}


def pasta_execucao(dag_id: str, run_id: str) -> str:
    """Uma pasta por execução do DAG: execuções diferentes nunca sobrescrevem os arquivos umas das outras."""
    return f"{RAIZ}/dados/output/airflow/{dag_id}/{re.sub(r'[^A-Za-z0-9_.-]', '_', run_id)}"


def pasta_jinja(dag_id: str) -> str:
    """A mesma pasta de `pasta_execucao`, como template do Airflow (o run_id só existe na execução). Os run_id do
    Airflow 3 só trazem letras, dígitos, `_ - .` e os `:` `+` da data, que viram `_`."""
    return f'{RAIZ}/dados/output/airflow/{dag_id}/{{{{ run_id | replace(":", "_") | replace("+", "_") }}}}'


def _q(valor: str) -> str:
    return shlex.quote(valor)


# Jinja com aspas duplas: os comandos põem os valores entre aspas simples (shlex.quote), que escaparia as simples.
XCOM_VERSAO_CORPUS = '{{ ti.xcom_pull(task_ids="regressao_ok", key="versao") }}'


def INGERIR_CORPUS(saida: str) -> str:  # noqa: N802 - comando, como as constantes acima
    return comando("worker.ingestao.corpus_juridico", "ingerir", "--saida", _q(saida))


def PROMOVER_CORPUS(versao_xcom: str, por: str) -> str:  # noqa: N802
    return comando("worker.ingestao.corpus_juridico", "promover", _q(versao_xcom), "--aprovado-por", _q(por))


def avaliar(motor: str, conjunto: str, pasta: str) -> str:
    return comando("avaliacao.rodar_avaliacao", "--motor", motor, "--conjunto", conjunto, "--saida",
                   f"{pasta}/{motor}-{conjunto}.json", "--cache", CACHE_AVALIACAO)


MOTOR_EM_USO = comando("worker.motores")


def PORTAO_MOTORES(pasta: str) -> str:  # noqa: N802
    """O portão decide com o motor em uso agora como `--atual` (fica nele no desvio; a decisão grava qual era)."""
    resultados = [f"--resultado {m}={pasta}/{m}-{c}.json" for m in MOTORES for c in CONJUNTOS_MOTOR]
    return (f'ATUAL=$({MOTOR_EM_USO} | tail -1) && '
            + comando("avaliacao.portao_motores", *resultados, "--atual", '"$ATUAL"', "--saida", f"{pasta}/decisao.json"))


def REGISTRAR_MOTOR(pasta: str) -> str:  # noqa: N802
    return comando("treino.motor_pyfunc", "--decisao", f"{pasta}/decisao.json", "--saida",
                   f"{pasta}/motor_registrado.json")


def PROMOVER_MOTOR(pasta: str, por: str) -> str:  # noqa: N802
    """candidato → aprovado (o promover confere o portão) → em-uso (atualiza em_uso.yml e linha_base.json)."""
    versao = f"$({BIN}/python -c \"import json; print(json.load(open('{pasta}/motor_registrado.json'))['versao'])\")"
    return (f"V={versao} && " + comando("treino.promover", "lexai-motor", "$V", "--para", "aprovado", "--por", _q(por))
            + f" && {BIN}/python -m treino.promover lexai-motor $V --para em-uso --por {_q(por)} --curadoria "
            + _q(f"aprovação no Airflow por {por}"))


SMOKE = comando("treino.smoke", "--api", '"$LEXAI_SMOKE_API"', "--pergunta-demo", "q_test_01")


def ROLLBACK_MOTOR(motivo: str, pasta: str) -> str:  # noqa: N802
    """Desfaz só a versão que esta execução promoveu: o trigger_rule one_failed também dispara com upstream_failed
    (uma avaliação que falha), e aí não há nada desta execução em uso para desfazer."""
    registrado = f"{pasta}/motor_registrado.json"
    versao = f"$({BIN}/python -c \"import json; print(json.load(open('{registrado}'))['versao'])\")"
    return (f"if [ -f {registrado} ]; then V={versao} && "
            + comando("treino.promover", "lexai-motor", "--rollback", "--por", "airflow", "--motivo", _q(motivo),
                      "--se-em-uso", "$V")
            + "; else echo 'nenhum candidato registrado nesta execução: nada a desfazer'; fi")
