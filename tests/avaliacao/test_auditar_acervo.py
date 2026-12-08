"""Evidência de #36/#43: contagens, privacidade do relatório e detecção de alterações no acervo."""
import copy
import json

import pytest

from avaliacao import auditar_acervo as auditor


def gravar(raiz, dados, sufixo="json"):
    caminho = raiz / f"dados.{sufixo}"
    if sufixo == "jsonl":
        caminho.write_text("\n".join(json.dumps(d) for d in dados) + "\n", encoding="utf-8")
    else:
        caminho.write_text(json.dumps(dados), encoding="utf-8")
    return caminho


def test_conta_ids_e_rastreio_sem_exportar_textos_ou_identificadores(tmp_path):
    dados = [{"id": "IDENTIDADE_SECRETA", "texto": "Contato: pessoa@exemplo.com, CPF 123.456.789-00.",
              "tipo_fonte": "ementa", "status": "pendente", "fonte": "fonte"},
             {"id": "IDENTIDADE_SECRETA", "texto": "texto", "tipo_fonte": "sumula",
              "status": "metadado pessoa@exemplo.com"},
             {"texto": "texto", "tipo_fonte": "pessoa@exemplo.com", "status": "aprovado"}]
    gravar(tmp_path, dados)
    spec = auditor.Conjunto("teste", "dados.json", "id", ("texto",), ("tipo_fonte", "status"), ("fonte",))
    resultado = auditor.analisar(tmp_path, spec)
    assert resultado["registros"] == 3
    assert resultado["ids_ausentes"] == 1
    assert resultado["ids_duplicados"] == 1
    assert resultado["rastreio_ausente"] == {"fonte": 2}
    assert resultado["sinais_identificadores"]["cpf_formatado"] == 1
    assert resultado["sinais_identificadores"]["email"] == 1
    assert resultado["distribuicoes"]["tipo_fonte"] == {"ementa": 1, "outro": 1, "sumula": 1}
    exportado = json.dumps(resultado)
    for privado in ("IDENTIDADE_SECRETA", "pessoa@exemplo.com", "123.456.789-00", "Contato:"):
        assert privado not in exportado


def test_json_e_jsonl_tem_mesma_identidade_semantica(tmp_path):
    dados = [{"id": "a", "texto": "ação"}, {"id": "b", "texto": "outro"}]
    gravar(tmp_path, dados)
    gravar(tmp_path, dados, "jsonl")
    a = auditor.analisar(tmp_path, auditor.Conjunto("a", "dados.json", "id"))
    b = auditor.analisar(tmp_path, auditor.Conjunto("b", "dados.jsonl", "id"))
    assert a["sha256_conteudo_json"] == b["sha256_conteudo_json"]
    assert a["sha256_arquivo"] != b["sha256_arquivo"]
    assert a["sinais_identificadores"] is None  # Ausência de varredura não é prova de ausência de sinais.


def test_ausente_e_json_invalido_nao_viram_conjunto_vazio_valido(tmp_path):
    spec = auditor.Conjunto("teste", "dados.json", "id")
    resultado = auditor.analisar(tmp_path, spec)
    assert resultado["disponivel"] is False and resultado["registros"] is None
    (tmp_path / "dados.json").write_text("DADO_PESSOAL_NAO_EXPORTAR", encoding="utf-8")
    with pytest.raises(ValueError) as erro:
        auditor.analisar(tmp_path, spec)
    assert "DADO_PESSOAL_NAO_EXPORTAR" not in str(erro.value)


def test_estado_local_distingue_roteiro_de_foto_capturada_e_nao_expoe_remoto(tmp_path):
    pasta = tmp_path / "dados/raw/fotos_grupo"
    pasta.mkdir(parents=True)
    fotos = [{"arquivo": "foto_01.jpg", "capturada": False}, {"arquivo": "foto_02.jpg", "capturada": True},
             {"arquivo": "../../../../fora.jpg", "capturada": True}]
    (pasta / "foto_02.jpg").write_bytes(b"fixture")
    (pasta / "gabarito.json").write_text(json.dumps({"fotos": fotos}), encoding="utf-8")
    config = tmp_path / ".dvc"
    config.mkdir()
    (config / "config").write_text("[core]\nremote = compartilhado\n[remote]\nurl=https://segredo@exemplo.com\n",
                                   encoding="utf-8")
    estado = auditor.estado_local(tmp_path)
    assert estado["fotos_planejadas"] == 3
    assert estado["fotos_declaradas_capturadas"] == 2
    assert estado["arquivos_foto_presentes"] == 1
    assert estado["remoto_dvc_configurado"] is True
    assert estado["remoto_dvc_testado"] is False
    assert "segredo" not in json.dumps(estado)
    (config / "config").write_text("linha invalida com SEGREDO\n", encoding="utf-8")
    assert auditor.estado_local(tmp_path)["configuracao_dvc_valida"] is False


def test_ensaio_sintetico_registra_residuo_em_vez_de_declarar_anonimizacao_completa(tmp_path):
    pasta = tmp_path / "avaliacao/multimodal/documentos"
    pasta.mkdir(parents=True)
    (pasta / "teste.txt").write_text("Nome Solto Exemplo apareceu sem rótulo de parte.", encoding="utf-8")
    (pasta / "gabarito.json").write_text(json.dumps({"teste": {"tipo_documento": "sentenca",
                                                              "nomes": ["Nome Solto Exemplo"]}}), encoding="utf-8")
    resultado = auditor.sinteticos(tmp_path)
    assert resultado["ensaio_anonimizador"][0]["nomes_ainda_presentes"] == 1
    assert "Nome Solto Exemplo" not in json.dumps(resultado)


def test_conferencia_ignora_maquina_e_fim_de_linha_mas_detecta_mudanca_de_dados(tmp_path, monkeypatch):
    gravar(tmp_path, [{"id": "1", "texto": "acervo"}])
    conjunto = auditor.analisar(tmp_path, auditor.Conjunto("teste", "dados.json", "id", ("texto",)))
    snapshot = {"versao_auditoria": 1, "gerado_em": "ontem", "conjuntos": {"teste": conjunto},
                "sinteticos": {}, "teste_legislacao": {}, "estado_local": {"fotos_planejadas": 20}}
    atual = copy.deepcopy(snapshot)
    atual["gerado_em"] = "hoje"
    atual["estado_local"] = {"fotos_planejadas": 0}
    atual["conjuntos"]["teste"]["sha256_arquivo"] = "bytes de outro fim de linha"
    atual["conjuntos"]["teste"]["bytes"] += 2
    assert auditor.comparavel(snapshot) == auditor.comparavel(atual)
    evidencia = tmp_path / auditor.SAIDA
    evidencia.parent.mkdir(parents=True)
    evidencia.write_text(json.dumps(snapshot), encoding="utf-8")
    antes = evidencia.read_bytes()
    monkeypatch.setattr(auditor, "RAIZ", tmp_path)
    monkeypatch.setattr(auditor, "auditar", lambda: atual)
    monkeypatch.setattr("sys.argv", ["auditar_acervo", "--conferir"])
    auditor.main()
    atual["conjuntos"]["teste"]["sha256_conteudo_json"] = "mudou"
    with pytest.raises(SystemExit) as erro:
        auditor.main()
    assert erro.value.code == 1
    assert evidencia.read_bytes() == antes  # Conferir não apaga a evidência de uma divergência.
