"""Qual motor responde: forçado → alias em-uso de lexai-motor → fixado → .env → agentes."""
from types import SimpleNamespace

from worker.modelos.registro import FIXADOS
from worker.motores import MODELO_MOTOR, MotorEscolhido, resolver_motor


class RegistroFalso:
    def __init__(self, tags=None, versao="3", falha=False):
        self.tags, self.versao, self.falha = tags, versao, falha

    def get_model_version_by_alias(self, nome, alias):
        assert (nome, alias) == ("lexai-motor", "em-uso")
        if self.falha or self.tags is None:
            raise RuntimeError("sem alias")
        return SimpleNamespace(version=self.versao, tags=self.tags)


reg_v36 = RegistroFalso({"motor": "v36"})


def reg_tag(motor):
    return RegistroFalso({"motor": motor})


def test_alias_do_mlflow_tem_precedencia():
    assert resolver_motor(cliente=reg_v36, fixados={}, env={}) == MotorEscolhido("v36", "3", "mlflow")


def test_forcar_vence_tudo():
    assert resolver_motor(cliente=reg_v36, env={"LEXAI_MOTOR_FORCAR": "agentes"}).nome == "agentes"
    assert resolver_motor(cliente=reg_v36, env={"LEXAI_MOTOR_FORCAR": "agentes"}).origem == "forcado"


def test_motor_desconhecido_cai_no_padrao():
    assert resolver_motor(cliente=reg_tag("gpt5"), fixados={}, env={}) == MotorEscolhido("agentes", "-", "padrao")


def test_motor_desconhecido_cai_na_fonte_seguinte():
    fixados = {MODELO_MOTOR: {"motor": "v36", "versao": "x"}}
    assert resolver_motor(cliente=reg_tag("gpt5"), fixados=fixados, env={}) == MotorEscolhido("v36", "x", "fixado")


def test_sem_mlflow_usa_fixado():
    assert resolver_motor(cliente=None, fixados={"lexai-motor": {"motor": "v36", "versao": "x"}}, env={}).origem == "fixado"


def test_mlflow_sem_alias_usa_fixado():
    fixados = {MODELO_MOTOR: {"motor": "agentes", "versao": "y"}}
    assert resolver_motor(cliente=RegistroFalso(falha=True), fixados=fixados, env={}).origem == "fixado"


def test_env_quando_nao_ha_registro_nem_fixado():
    assert resolver_motor(cliente=None, fixados={}, env={"LEXAI_MOTOR": "v36"}) == MotorEscolhido("v36", "-", "env")


def test_forcar_invalido_e_ignorado():
    assert resolver_motor(cliente=None, fixados={}, env={"LEXAI_MOTOR_FORCAR": "xyz"}).origem == "padrao"


def test_fixado_do_repositorio_e_agentes():
    assert FIXADOS[MODELO_MOTOR]["motor"] == "agentes"
    assert resolver_motor(cliente=None, env={}) == MotorEscolhido("agentes", FIXADOS[MODELO_MOTOR]["versao"], "fixado")


def test_v36_conecta_com_url_do_psycopg():
    """O v3.6 abre a conexão com psycopg puro, que recusa o `postgresql+psycopg://` do SQLAlchemy."""
    from worker.motores import url_psycopg

    assert url_psycopg("postgresql+psycopg://u:s@postgres:5432/lexai") == "postgresql://u:s@postgres:5432/lexai"
    assert url_psycopg("postgresql://u:s@h/db") == "postgresql://u:s@h/db"


def test_v36_registra_o_tipo_vector_na_conexao(monkeypatch):
    """Sem o `register_vector`, o psycopg recusa o vetor da busca (ndarray) e o v3.6 falha em todo caso que busca."""
    import pgvector.psycopg
    import psycopg

    from worker.motores import conectar_corpus

    conexao, registradas, urls = object(), [], []
    monkeypatch.setattr(psycopg, "connect", lambda url, **kw: urls.append(url) or conexao)
    monkeypatch.setattr(pgvector.psycopg, "register_vector", registradas.append)
    assert conectar_corpus("postgresql+psycopg://u:s@postgres:5432/lexai") is conexao
    assert registradas == [conexao] and urls == ["postgresql://u:s@postgres:5432/lexai"]
