"""Smoke test pós-promoção (F4): uma pergunta da demo pelo caminho real do usuário (API → fila → worker → SSE).

O portão diz que a versão é boa no laboratório; o smoke diz que ela responde em produção (alias resolvido, worker no
ar, LLM e banco acessíveis). Passa se chegar `concluido` com pelo menos uma frase com fonte. No DAG `lexai_motor`,
reprovar dispara o rollback (Tarefa 22).

    LEXAI_SMOKE_USUARIO=... LEXAI_SMOKE_SENHA=... uv run python -m treino.smoke --api http://localhost:8000 \\
        --pergunta-demo q_test_01

O motivo devolvido vai para log e para o Airflow: só contagens e o motor, nunca texto da pergunta ou da resposta.
As credenciais vêm do ambiente (argumentos aparecem no `ps`). Prazo padrão de 360 s: no M4, a 1ª pergunta depois de
reiniciar o worker (o caso de toda promoção) levou 170 s; com o modelo carregado, 95 s (medido em 04/12).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import httpx

from avaliacao.conjuntos import carregar


def _eventos(resposta: httpx.Response, prazo: float):
    for linha in resposta.iter_lines():
        if time.monotonic() > prazo:
            raise TimeoutError
        if linha.startswith("data:"):
            yield json.loads(linha[5:].strip())


def smoke(api: str, usuario: str, senha: str, pergunta: str, timeout: float = 360,
          cliente: httpx.Client | None = None) -> tuple[bool, str]:
    api = api.rstrip("/")
    c = cliente or httpx.Client(timeout=httpx.Timeout(30, read=timeout))
    prazo = time.monotonic() + timeout
    try:
        r = c.post(f"{api}/auth/login", json={"email": usuario, "senha": senha})
        if r.status_code != 200:
            return False, "login recusado" if r.status_code in (401, 403) else f"login HTTP {r.status_code}"
        # O login só grava o cookie de sessão. Ele é Secure e o smoke fala HTTP pela rede interna, então o cliente não
        # o reenviaria sozinho: o mesmo token vai como Bearer, que o backend também aceita.
        token = r.cookies.get("lexai_sessao")
        if not token:
            return False, "login sem cookie de sessão"
        cab = {"Authorization": f"Bearer {token}"}
        r = c.post(f"{api}/tarefas/perguntas", json={"pergunta": pergunta}, headers=cab)
        if r.status_code != 200:
            return False, f"pergunta HTTP {r.status_code}"
        tarefa = r.json()["tarefa_id"]
        com_fonte = 0
        with c.stream("GET", f"{api}/tarefas/{tarefa}/eventos", headers=cab) as resp:
            if resp.status_code != 200:
                return False, f"eventos HTTP {resp.status_code}"
            for e in _eventos(resp, prazo):
                if e.get("tipo") == "frase" and str(e.get("fonte") or "").strip():
                    com_fonte += 1
                elif e.get("tipo") == "erro":
                    return False, "evento erro"
                elif e.get("tipo") == "concluido":
                    motor = (e.get("versoes") or {}).get("motor") or "-"
                    return com_fonte > 0, f"{com_fonte} frases com fonte, motor={motor}"
        return False, f"fluxo terminou sem concluido ({com_fonte} frases com fonte)"
    except TimeoutError:
        return False, f"sem concluido em {timeout:.0f}s"
    except httpx.HTTPError as ex:
        return False, f"falha de rede: {type(ex).__name__}"
    finally:
        if cliente is None:
            c.close()


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", required=True)
    ap.add_argument("--pergunta-demo", default="q_test_01")
    ap.add_argument("--timeout", type=float, default=360)
    a = ap.parse_args(argv)
    usuario, senha = os.getenv("LEXAI_SMOKE_USUARIO"), os.getenv("LEXAI_SMOKE_SENHA")
    if not (usuario and senha):
        ap.error("defina LEXAI_SMOKE_USUARIO e LEXAI_SMOKE_SENHA")
    caso = next((c for c in carregar("demo") if c.id == a.pergunta_demo), None)
    if caso is None:
        ap.error(f"pergunta da demo desconhecida: {a.pergunta_demo}")
    t0 = time.monotonic()
    ok, motivo = smoke(a.api, usuario, senha, caso.pergunta, timeout=a.timeout)
    print(f"smoke {'ok' if ok else 'REPROVADO'}: {motivo} ({time.monotonic() - t0:.0f}s)")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
