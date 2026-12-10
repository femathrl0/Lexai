"""Avaliador único dos motores de resposta (F3): um motor, um conjunto, uma execução comparável no MLflow.

    uv run python -m avaliacao.rodar_avaliacao --motor {agentes,v36} --conjunto {demo,regressao,advogado} \\
        [--cache DIR] [--gravadas DIR] [--saida resultado.json] [--referencia]

- Experimento `lexai-avaliacao-motor`; execução `{motor}-{conjunto}-{AAAAMMDD-HHMM}`; parâmetros: motor, versão,
  conjunto e o sha256 dele, modelo e backend da LLM, hash do prompt; artefato: `resultado.json`.
- `--cache DIR`: a resposta de cada caso fica em `DIR/<motor>/<sha256(versão+pergunta)>.json` e é reaproveitada
  (cabe no limite da API gratuita; uma reexecução da tarefa no Airflow não refaz o que já respondeu).
- `--gravadas DIR`: só lê respostas já gravadas, sem chamar o motor (o caso sem gravação conta como falha).
- `--referencia`: grava `avaliacao/monitoramento/referencia_respostas.csv` (deriva das respostas, treino/deriva.py).
- Uma exceção num caso vira falha (`n_falhas`) e a avaliação segue.
- `LEXAI_MOTOR_DUBLE=1`: motores gravados e verificador falso (`avaliacao/dubles.py`), para o teste a seco dos DAGs.

A última linha impressa é o run_id.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from statistics import mean
from typing import Any

from avaliacao.conjuntos import Caso, carregar, sha256_conjunto
from avaliacao.metricas_resposta import Resposta, agregar, metricas_caso

EXPERIMENTO = "lexai-avaliacao-motor"
RAIZ = Path(__file__).resolve().parents[1]


# Sobe quando o formato da resposta gravada muda: a 2 guarda o trecho inteiro (a 1 tinha o corte de 600 da tela).
FORMATO_CACHE = 2


def _chave(motor, caso: Caso) -> str:
    return hashlib.sha256(f"{motor.versao}\n{caso.pergunta}\n{FORMATO_CACHE}".encode()).hexdigest()


def completar_trechos(eventos: list[dict], resultado: Any) -> list[dict]:
    """O evento de frase leva só o começo do trecho (o que cabe na tela); a avaliação confere números e NLI contra o
    trecho inteiro, que o motor de agentes devolve em `resultado.evidencias.trechos`."""
    inteiros = {t.id: t.texto for t in getattr(getattr(resultado, "evidencias", None), "trechos", None) or []}
    for e in eventos:
        if e.get("tipo") == "frase" and e.get("trecho_id") in inteiros:
            e["trecho_texto"] = inteiros[e["trecho_id"]]
    return eventos


def _nli(eventos: list[dict], verificador) -> float | None:
    if verificador is None:
        return None
    ps = [float(verificador.verificar(e["texto"], e.get("trecho_texto") or "")[1]["sustenta"])
          for e in eventos if e.get("tipo") == "frase" and e.get("trecho_texto")]
    return round(mean(ps), 4) if ps else None


def _responder(motor, caso: Caso, verificador) -> Resposta:
    from worker.modelos.rastro import resumo_resposta

    eventos: list[dict] = []
    motor.publicar = lambda e: eventos.append(e.model_dump(mode="json"))
    t0 = time.perf_counter()
    try:
        resultado = motor.responder(caso.pergunta, tarefa_id=f"aval-{caso.id}")
        completar_trechos(eventos, resultado)
        segundos = round(time.perf_counter() - t0, 3)
        resumo = resumo_resposta(motor.etapas(resultado), motor=motor.nome, versao=motor.versao)
    except Exception as ex:  # noqa: BLE001 - a falha de um caso é medida, não interrompe a avaliação
        return Resposta(caso.id, eventos, round(time.perf_counter() - t0, 3), 0, type(ex).__name__)
    return Resposta(caso.id, eventos, segundos, int(resumo.get("tokens_saida") or 0), None,
                    nli=_nli(eventos, verificador), resumo=resumo)


def _gravadas_por_caso(pasta: Path) -> dict[str, Resposta]:
    """As respostas gravadas por uma rodada real, pelo id do caso (a mais recente vale): quem relê é outro motor."""
    por_caso: dict[str, Resposta] = {}
    for arq in sorted(pasta.glob("*.json"), key=lambda a: a.stat().st_mtime) if pasta.exists() else []:
        r = Resposta(**json.loads(arq.read_text(encoding="utf-8")))
        por_caso[r.caso_id] = r
    return por_caso


def rodar(motor, casos: list[Caso], cache: Path | None = None, verificador=None,
          so_gravadas: bool = False) -> list[Resposta]:
    respostas = []
    gravadas = _gravadas_por_caso(cache / motor.nome) if so_gravadas and cache else {}
    for caso in casos:
        if so_gravadas:
            respostas.append(gravadas.get(caso.id) or Resposta(caso.id, [], 0.0, 0, "SemGravacao"))
            continue
        arq = cache / motor.nome / f"{_chave(motor, caso)}.json" if cache else None
        if arq is not None and arq.exists():
            respostas.append(Resposta(**json.loads(arq.read_text(encoding="utf-8"))))
            continue
        r = _responder(motor, caso, verificador)
        if arq is not None and r.erro is None:  # falha não vai para o cache: a próxima rodada tenta de novo
            arq.parent.mkdir(parents=True, exist_ok=True)
            arq.write_text(json.dumps(asdict(r), ensure_ascii=False), encoding="utf-8")
        respostas.append(r)
    return respostas


def prompt_sha256(motor: str) -> str:
    """12 primeiros hex do prompt do motor: o do Analista (agentes) ou o da versão congelada do v3.6."""
    if motor == "agentes":
        from worker.evidencia.agentes.analise import PROMPT_SHA256

        return PROMPT_SHA256[:12]
    congelada = RAIZ / "worker" / "evidencia" / "versao_congelada.json"
    return hashlib.sha256(congelada.read_bytes()).hexdigest()[:12] if congelada.exists() else "-"


def rodar_e_registrar(motor, casos: list[Caso], saida: Path, conjunto: str = "-", cache: Path | None = None,
                      verificador=None, so_gravadas: bool = False) -> str:
    from treino.comum import registrar_execucao, tags_padrao

    respostas = rodar(motor, casos, cache=cache, verificador=verificador, so_gravadas=so_gravadas)
    linhas = [metricas_caso(c, r) for c, r in zip(casos, respostas, strict=True)]
    agregado = agregar(linhas, float(os.getenv("LEXAI_PRECO_POR_MIL_TOKENS", "0")))
    resultado: dict[str, Any] = dict(motor=motor.nome, versao=motor.versao, conjunto=conjunto, agregado=agregado,
                                     casos=linhas, respostas=[r.resumo for r in respostas])
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    parametros = dict(motor=motor.nome, versao_motor=motor.versao, conjunto=conjunto,
                      conjunto_sha256=sha256_conjunto(casos), modelo_llm=os.getenv("LLM_API_MODELO") if
                      os.getenv("LLM_BACKEND") == "api" else os.getenv("LLM_MODELO", "qwen3:8b"),
                      llm_backend=os.getenv("LLM_BACKEND", "ollama"), prompt_sha256=prompt_sha256(motor.nome),
                      so_gravadas=so_gravadas)
    run_id = registrar_execucao(experimento=EXPERIMENTO, nome=f"{motor.nome}-{conjunto}-{datetime.now():%Y%m%d-%H%M}",
                                parametros=parametros, metricas=agregado,
                                tags=tags_padrao(avaliacao="motor", motor=motor.nome, conjunto=conjunto),
                                artefatos=[saida])
    resultado["run_id"] = run_id
    saida.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
    return run_id


def gravar_referencia(saida: Path, destino: Path | None = None) -> Path:
    """O resumo numérico das respostas desta avaliação vira a referência da deriva das respostas."""
    import csv

    from treino.deriva import COLUNAS_RESPOSTA, REFERENCIA_RESPOSTAS

    destino = destino or REFERENCIA_RESPOSTAS
    respostas = [r for r in json.loads(saida.read_text(encoding="utf-8"))["respostas"] if r]
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS_RESPOSTA, extrasaction="ignore")
        w.writeheader()
        for r in respostas:
            w.writerow({**r, "sem_fonte": int(bool(r.get("sem_fonte")))})
    return destino


def _motor_e_verificador(nome: str):
    if os.getenv("LEXAI_MOTOR_DUBLE") == "1":
        from avaliacao.dubles import motores_gravados
        from tests.agentes.fakes import VerificadorFalso

        return motores_gravados()[nome], VerificadorFalso()
    from worker.evidencia.verificador import VerificadorNLI
    from worker.modelos.registro import em_uso
    from worker.motores import MotorEscolhido, montar_motor

    nli = em_uso()["verificador_nli"]
    return montar_motor(MotorEscolhido(nome, "avaliacao", "forcado")), VerificadorNLI(nli.repo, revisao=nli.revisao)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--motor", required=True, choices=["agentes", "v36"])
    ap.add_argument("--conjunto", required=True, choices=["demo", "regressao", "advogado"])
    ap.add_argument("--cache", type=Path)
    ap.add_argument("--gravadas", type=Path, help="só respostas já gravadas neste diretório, sem chamar o motor")
    ap.add_argument("--saida", type=Path, default=Path("resultado.json"))
    ap.add_argument("--referencia", action="store_true")
    a = ap.parse_args(argv)
    casos = carregar(a.conjunto)
    if a.gravadas:
        from avaliacao.dubles import motores_gravados

        motor, verificador = motores_gravados()[a.motor], None  # só nome e versão importam: nada é chamado
        run_id = rodar_e_registrar(motor, casos, a.saida, a.conjunto, cache=a.gravadas, so_gravadas=True)
    else:
        motor, verificador = _motor_e_verificador(a.motor)
        run_id = rodar_e_registrar(motor, casos, a.saida, a.conjunto, cache=a.cache, verificador=verificador)
    if a.referencia:
        print(gravar_referencia(a.saida))
    print(run_id)


if __name__ == "__main__":
    main()
