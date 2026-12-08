import json
from types import SimpleNamespace

import pytest
import yaml

from treino.promover import PromocaoInvalida, atualizar_fixados, atualizar_linha_base, promover, rollback, verificar_portao

LINHA_BASE = {"modelos": {"m": {"metricas": {"f1_macro": {"valor": 0.9, "direcao": "maior", "tolerancia": 0.01}},
                                "erros_graves": {}}}}


class MV:
    def __init__(self, version):
        self.version, self.tags = version, {"estagio": "candidato", "avaliacao_run_id": "run-m"}


class Registro:
    def __init__(self, n):
        self.versoes = {str(i): MV(str(i)) for i in range(1, n + 1)}
        self.aliases = {}
        self.runs = {"run-m": SimpleNamespace(data=SimpleNamespace(tags={}, metrics={"f1_macro": 0.95}))}

    def get_run(self, run_id):
        if run_id not in self.runs:
            raise RuntimeError(f"run {run_id} não existe")
        return self.runs[run_id]

    def get_model_version(self, nome, v):
        return self.versoes[str(v)]

    def get_model_version_by_alias(self, nome, alias):
        if alias not in self.aliases:
            raise RuntimeError
        return self.versoes[self.aliases[alias]]

    def set_registered_model_alias(self, nome, alias, v):
        self.aliases[alias] = str(v)

    def delete_registered_model_alias(self, nome, alias):
        self.aliases.pop(alias, None)

    def set_model_version_tag(self, nome, v, k, val):
        self.versoes[str(v)].tags[k] = val


def test_em_uso_exige_aprovado_e_curadoria(tmp_path):
    reg, log = Registro(1), tmp_path / "c.md"
    with pytest.raises(PromocaoInvalida):
        promover(reg, "m", "1", "em-uso", "Felipe", "Laisa", changelog=log)
    promover(reg, "m", "1", "aprovado", "Felipe", changelog=log, linha_base=LINHA_BASE)
    with pytest.raises(PromocaoInvalida):
        promover(reg, "m", "1", "em-uso", "Felipe", None, changelog=log)
    promover(reg, "m", "1", "em-uso", "Felipe", "Laisa", changelog=log)
    assert reg.aliases["em-uso"] == "1" and reg.versoes["1"].tags["aprovado_por_curadoria"] == "Laisa"


def test_promocao_guarda_anterior_e_rollback_volta(tmp_path):
    reg, log = Registro(2), tmp_path / "c.md"
    for v in ("1", "2"):
        promover(reg, "m", v, "aprovado", "F", changelog=log, linha_base=LINHA_BASE)
        promover(reg, "m", v, "em-uso", "F", "L", changelog=log)
    assert reg.aliases == {"aprovado": "2", "em-uso": "2", "anterior": "1"}
    assert reg.versoes["1"].tags["estagio"] == "historico"
    rollback(reg, "m", "F", "regressão", changelog=log)
    assert reg.aliases["em-uso"] == "1" and "anterior" not in reg.aliases
    assert log.read_text().count("\n| ") >= 5 and "rollback" in log.read_text()


def test_rollback_sem_anterior_nem_em_uso_falha(tmp_path):
    with pytest.raises(PromocaoInvalida):
        rollback(Registro(1), "m", "F", "x", changelog=tmp_path / "c.md")


def test_rollback_sem_anterior_remove_em_uso(tmp_path):
    reg = Registro(1)
    reg.aliases["em-uso"] = "1"
    msg = rollback(reg, "lexai-motor", "Felipe", "smoke falhou", changelog=tmp_path / "c.md")
    assert "em-uso" not in reg.aliases and "fixado" in msg and reg.versoes["1"].tags["estagio"] == "historico"
    assert "rollback (v1 → fixado)" in (tmp_path / "c.md").read_text()


def _reg_motor(vencedor, motor, portao="aprovado"):
    reg = Registro(1)
    reg.versoes["1"].tags.update(motor=motor, avaliacao_run_id="run-p")
    reg.runs["run-p"] = SimpleNamespace(data=SimpleNamespace(tags={"portao": portao, "vencedor": vencedor}, metrics={}))
    return reg


def test_aprovado_exige_portao(tmp_path, monkeypatch):
    reg = Registro(1)
    reg.versoes["1"].tags = {"estagio": "candidato", "motor": "v36"}  # sem avaliacao_run_id
    with pytest.raises(PromocaoInvalida, match="sem execução de avaliação"):
        promover(reg, "lexai-motor", "1", "aprovado", "Felipe", changelog=tmp_path / "c.md")


def test_aprovado_exige_vencedor_igual(tmp_path):
    with pytest.raises(PromocaoInvalida, match="vencedor"):
        promover(_reg_motor("agentes", motor="v36"), "lexai-motor", "1", "aprovado", "F", changelog=tmp_path / "c.md")
    with pytest.raises(PromocaoInvalida, match="portao"):
        promover(_reg_motor("v36", motor="v36", portao="desvio"), "lexai-motor", "1", "aprovado", "F",
                 changelog=tmp_path / "c.md")
    promover(_reg_motor("v36", motor="v36"), "lexai-motor", "1", "aprovado", "F", changelog=tmp_path / "c.md")


def test_portao_de_regressao_nos_outros_modelos():
    reg = Registro(1)
    assert verificar_portao(reg, "m", "1", linha_base=LINHA_BASE) == []
    reg.runs["run-m"].data.metrics["f1_macro"] = 0.5
    assert verificar_portao(reg, "m", "1", linha_base=LINHA_BASE)
    assert verificar_portao(reg, "sem_ref", "1", linha_base=LINHA_BASE) == ["sem_ref: sem referência em linha_base.json"]


def test_em_uso_atualiza_fixado_sem_perder_comentarios(tmp_path):
    fix = tmp_path / "em_uso.yml"
    fix.write_text("# comentário de topo\nreranker:\n  tipo: hf\n  repo: a/b\n  revisao: abc\n"
                   "# motor\nlexai-motor:\n  tipo: motor\n  motor: agentes\n  versao: agentes@1\n", encoding="utf-8")
    atualizar_fixados("lexai-motor", {"motor": "v36", "versao": "v36@2", "estagio": "em-uso"}, caminho=fix)
    texto = fix.read_text(encoding="utf-8")
    d = yaml.safe_load(texto)
    assert d["lexai-motor"] == {"tipo": "motor", "motor": "v36", "versao": "v36@2"}
    assert d["reranker"]["revisao"] == "abc" and "# comentário de topo" in texto and "# motor" in texto


def test_linha_base_so_para_quem_ja_esta(tmp_path):
    lb = tmp_path / "lb.json"
    lb.write_text(json.dumps(LINHA_BASE))
    assert atualizar_linha_base("m", {"f1_macro": 0.95}, caminho=lb) is True
    assert json.loads(lb.read_text())["modelos"]["m"]["metricas"]["f1_macro"]["valor"] == 0.95
    assert atualizar_linha_base("lexai-motor", {"x": 1.0}, caminho=lb) is False


def test_em_uso_com_arquivos_atualiza_os_dois(tmp_path):
    reg, log, fix, lb = Registro(1), tmp_path / "c.md", tmp_path / "f.yml", tmp_path / "lb.json"
    fix.write_text("m:\n  tipo: regras\n  versao: r@1\n", encoding="utf-8")
    lb.write_text(json.dumps(LINHA_BASE))
    promover(reg, "m", "1", "aprovado", "F", changelog=log, linha_base=LINHA_BASE)
    promover(reg, "m", "1", "em-uso", "F", "L", changelog=log, fixados=fix, arquivo_linha_base=lb)
    assert yaml.safe_load(fix.read_text())["m"]["versao"] == "1"
    assert json.loads(lb.read_text())["modelos"]["m"]["metricas"]["f1_macro"]["valor"] == 0.95


def test_reescrever_com_os_mesmos_valores_nao_muda_o_arquivo(tmp_path):
    fix = tmp_path / "em_uso.yml"
    original = ("# topo\nsegmentador:\n  tipo: regras\n  versao: marcadores@2026-11-27\nverificador_nli:\n  tipo: hf\n"
                "  repo: MoritzLaurer/mDeBERTa-v3-base-mnli-xnli\n  revisao: 8adb042d\n"
                "  limiares: {sustenta: 0.55, sobreposicao_lexical: 0.2}\n")
    fix.write_text(original, encoding="utf-8")
    atualizar_fixados("segmentador", {"tipo": "regras", "versao": "marcadores@2026-11-27"}, caminho=fix)
    atualizar_fixados("verificador_nli", {"repo": "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli"}, caminho=fix)
    assert fix.read_text(encoding="utf-8") == original


def test_rollback_restaura_o_fixado_de_antes_da_promocao(tmp_path):
    """Achado no teste a seco: a promoção reescreve o fixado; sem restaurar, o rollback 'volta' ao motor que falhou."""
    reg, log, fix = Registro(1), tmp_path / "c.md", tmp_path / "f.yml"
    original = "# motor\nlexai-motor:\n  tipo: motor\n  motor: agentes\n  versao: agentes@2026-12-04\n"
    fix.write_text(original, encoding="utf-8")
    reg.versoes["1"].tags.update(motor="v36", versao="v36@2026-12-07")
    reg.runs["run-m"].data.tags.update(portao="aprovado", vencedor="v36")
    promover(reg, "lexai-motor", "1", "aprovado", "F", changelog=log)
    promover(reg, "lexai-motor", "1", "em-uso", "F", "L", changelog=log, fixados=fix)
    assert yaml.safe_load(fix.read_text())["lexai-motor"]["motor"] == "v36"
    rollback(reg, "lexai-motor", "F", "smoke falhou", changelog=log, fixados=fix)
    assert fix.read_text(encoding="utf-8") == original


def test_rollback_condicional_so_desfaz_a_versao_desta_execucao(tmp_path):
    """Achado no teste a seco: one_failed também dispara com upstream_failed; uma avaliação que falha não pode
    reverter o motor saudável que já estava em uso."""
    reg = Registro(2)
    reg.aliases.update({"em-uso": "1"})
    msg = rollback(reg, "lexai-motor", "F", "avaliar falhou", changelog=tmp_path / "c.md", se_em_uso="2")
    assert reg.aliases["em-uso"] == "1" and "nada a desfazer" in msg
    assert not (tmp_path / "c.md").exists()
    rollback(reg, "lexai-motor", "F", "smoke falhou", changelog=tmp_path / "c.md", se_em_uso="1")
    assert "em-uso" not in reg.aliases
    assert "nada a desfazer" in rollback(Registro(1), "m", "F", "x", changelog=tmp_path / "c.md", se_em_uso="1")
