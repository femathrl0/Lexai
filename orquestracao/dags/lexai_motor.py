"""Ciclo de vida do motor de resposta: avaliar os dois → portão → aprovação → promoção → smoke test → rollback.

Dispara quando o corpus em uso muda (`lexai_corpus`) ou quando os prompts mudam (`lexai_manutencao.checar_prompts`),
e também à mão. Uma execução por vez; as quatro avaliações (motor × conjunto) rodam uma de cada vez
(`max_active_tis_per_dag=1`): o M4 não aguenta duas avaliações com o qwen3:8b ao mesmo tempo.

- `portao`: regra de `avaliacao/portao_motores.py` (veto; fonte esperada e NLI; latência só desempata), com o motor
  em uso como `--atual`;
- `precisa_promover`: para aqui no desvio ou se o vencedor já está em uso;
- `aprovacao_felipe`: a tabela dos dois motores na tela do Airflow; rejeitar pula o resto, sem falha;
- `promover_em_uso`: aprovado (o promover confere de novo o portão) → em-uso;
- `rollback`: roda se o smoke falhar. `one_failed` também dispara com upstream_failed, então o comando só desfaz se
  o em-uso for a versão registrada nesta execução. Sem versão anterior, remove o em-uso; nos dois casos, o fixado
  (`worker/modelos/em_uso.yml`) volta a ser o de antes da promoção.

O `em_uso.yml` reescrito pela promoção fica no contêiner: o PR com o fixado continua manual. Teste a seco: Variable
`lexai_motor_duble=1` (motores gravados, sem LLM).
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.hitl import ApprovalOperator
from airflow.sdk import DAG, Asset, get_current_context, task

from orquestracao.avisos import ao_falhar
from orquestracao.etapas import (
    ASSET_CORPUS,
    ASSET_PROMPTS,
    CONJUNTOS_MOTOR,
    ENV_TAREFAS,
    MOTORES,
    PORTAO_MOTORES,
    PROMOVER_MOTOR,
    REGISTRAR_MOTOR,
    ROLLBACK_MOTOR,
    SMOKE,
    avaliar,
    pasta_jinja,
)

PASTA = pasta_jinja("lexai_motor")
BASH = dict(env=ENV_TAREFAS, append_env=True)

with DAG(
    dag_id="lexai_motor",
    description="avalia os dois motores, portão, aprovação do Felipe, promoção, smoke test e rollback",
    schedule=(Asset(ASSET_CORPUS) | Asset(ASSET_PROMPTS)),
    start_date=datetime(2026, 12, 4),
    catchup=False,
    max_active_runs=1,
    default_args={"on_failure_callback": ao_falhar},
    tags=["lexai", "motor", "mlops"],
) as dag:
    avaliacoes = BashOperator.partial(task_id="avaliar", max_active_tis_per_dag=1, **BASH).expand(
        bash_command=[avaliar(m, c, PASTA) for m in MOTORES for c in CONJUNTOS_MOTOR])
    portao = BashOperator(task_id="portao", bash_command=PORTAO_MOTORES(PASTA), **BASH)

    @task.short_circuit(task_id="precisa_promover")
    def precisa_promover() -> bool:
        from orquestracao.decisoes import precisa_promover as decidir
        from orquestracao.decisoes import resumo_para_aprovacao
        from orquestracao.etapas import pasta_execucao

        ctx = get_current_context()
        decisao = json.loads((Path(pasta_execucao("lexai_motor", ctx["run_id"])) / "decisao.json").read_text())
        ctx["ti"].xcom_push(key="vencedor", value=decisao["vencedor"])
        ctx["ti"].xcom_push(key="resumo", value=resumo_para_aprovacao(decisao, decisao["resultados"]))
        segue = decidir(decisao, decisao.get("atual", "agentes"))
        print(decisao["motivo"], "| em uso:", decisao.get("atual"), "| promover:", segue)
        return segue

    registrar = BashOperator(task_id="registrar_candidato", bash_command=REGISTRAR_MOTOR(PASTA), **BASH)
    aprovacao = ApprovalOperator(
        task_id="aprovacao_felipe",
        subject='Promover o motor {{ ti.xcom_pull(task_ids="precisa_promover", key="vencedor") }}?',
        body='{{ ti.xcom_pull(task_ids="precisa_promover", key="resumo") }}',
    )
    promover = BashOperator(task_id="promover_em_uso", bash_command=PROMOVER_MOTOR(PASTA, "Felipe (Airflow)"), **BASH)
    smoke = BashOperator(task_id="smoke", bash_command=SMOKE, **BASH)
    rollback = BashOperator(task_id="rollback", bash_command=ROLLBACK_MOTOR("smoke falhou na execução {{ run_id }}", PASTA),
                            trigger_rule="one_failed", **BASH)

    avaliacoes >> portao >> precisa_promover() >> registrar >> aprovacao >> promover >> smoke >> rollback
