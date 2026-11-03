import json
from datetime import datetime, timezone

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text

from app.config import BASE_DIR


def _cfg(url: str) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(BASE_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    return cfg


def test_banco_do_mvp_vira_multiempresa_sem_perder_dados(tmp_path):
    url = f"sqlite:///{tmp_path}/mvp.db"
    cfg = _cfg(url)
    command.upgrade(cfg, "0001")

    engine = create_engine(url)
    agora = datetime.now(timezone.utc)
    with engine.begin() as con:
        con.execute(text(
            "INSERT INTO sistemas_laje (nome, altura_cm, enchimento, intereixo_m, comp_bloco_m, consumo_concreto_m3m2,"
            " vao_max_m, preco_vigota_m, preco_bloco_un, ativo) VALUES ('H12', 16, 'EPS', .42, 1, .065, 5, 11.5, 8, 1)"))
        con.execute(text("INSERT INTO configuracao (id, dados) VALUES (1, :d)"), {"d": json.dumps({"precos": {}})})
        for cliente in ("Antigo 1", "Antigo 2"):
            con.execute(text(
                "INSERT INTO orcamentos (cliente, obra, cidade, telefone, status, area_m2, total, dados, criado_em,"
                " atualizado_em) VALUES (:c, '', '', '', 'aprovado', 50, 5000, '{}', :t, :t)"), {"c": cliente, "t": agora})

    command.upgrade(cfg, "head")

    with engine.connect() as con:
        empresas = con.execute(text("SELECT id, nome, plano FROM empresas")).all()
        assert len(empresas) == 1 and empresas[0][1] == "Minha fábrica"
        eid = empresas[0][0]
        for tabela in ("sistemas_laje", "configuracao", "orcamentos"):
            assert con.execute(text(f"SELECT COUNT(*) FROM {tabela} WHERE empresa_id = :e"), {"e": eid}).scalar() > 0
            assert con.execute(text(f"SELECT COUNT(*) FROM {tabela} WHERE empresa_id IS NULL")).scalar() == 0
        assert [r[0] for r in con.execute(text("SELECT numero FROM orcamentos ORDER BY numero"))] == [1, 2]
        # 0003: resumo calculado e data de status preenchida para os orçamentos antigos
        linha = con.execute(text("SELECT resumo, status_em FROM orcamentos LIMIT 1")).one()
        assert json.loads(linha[0])["ambientes"] == 0 and linha[1] is not None

    assert {"usuarios", "empresas", "tokens_senha"} <= set(inspect(engine).get_table_names())

    command.downgrade(cfg, "0001")
    assert "usuarios" not in inspect(engine).get_table_names()


def test_banco_novo_sobe_direto_para_a_ultima_versao(tmp_path):
    url = f"sqlite:///{tmp_path}/novo.db"
    command.upgrade(_cfg(url), "head")
    engine = create_engine(url)
    with engine.connect() as con:
        assert con.execute(text("SELECT COUNT(*) FROM empresas")).scalar() == 0
        ultima = ScriptDirectory.from_config(_cfg(url)).get_current_head()
        assert con.execute(text("SELECT version_num FROM alembic_version")).scalar() == ultima


def test_planta_sai_de_dados_para_a_coluna_e_volta_no_downgrade(tmp_path):
    url = f"sqlite:///{tmp_path}/planta.db"
    cfg = _cfg(url)
    command.upgrade(cfg, "0008")
    engine = create_engine(url)
    agora = datetime.now(timezone.utc)
    planta = {"linhas": [[[0, 0], [1, 1]]], "ambientes": [{"id": "A1"}]}
    with engine.begin() as con:
        con.execute(text("INSERT INTO empresas (nome, cnpj, plano, ativa, criado_em) VALUES ('F', '', 'basico', 1, :t)"), {"t": agora})
        for i, dados in enumerate([{"tipo": "planta", "planta": planta, "itens": [1]}, {"tipo": "rapido", "planta": None},
                                   {"tipo": "rapido"}], start=1):
            con.execute(text(
                "INSERT INTO orcamentos (empresa_id, numero, cliente, obra, cidade, telefone, status, area_m2, total, dados,"
                " resumo, status_em, criado_em, atualizado_em) VALUES (1, :n, 'C', '', '', '', 'aprovado', 1, 1, :d, '{}',"
                " :t, :t, :t)"), {"n": i, "d": json.dumps(dados), "t": agora})
        con.execute(text(
            "INSERT INTO projetos (empresa_id, numero, orcamento_id, status, area_m2, paineis, dados, observacoes, criado_em,"
            " status_em) VALUES (1, 1, 1, 'emitido', 1, '[]', :d, '', :t, :t)"),
            {"d": json.dumps({"planta": planta, "producao": []}), "t": agora})
        # projeto de planta antiga: o orçamento foi editado depois que ele foi cancelado
        con.execute(text(
            "INSERT INTO projetos (empresa_id, numero, orcamento_id, status, area_m2, paineis, dados, observacoes, criado_em,"
            " status_em) VALUES (1, 2, 1, 'cancelado', 1, '[]', :d, '', :t, :t)"),
            {"d": json.dumps({"planta": {"linhas": [], "antiga": True}}), "t": agora})

    command.upgrade(cfg, "head")
    with engine.connect() as con:
        orc = [(json.loads(d), json.loads(p) if p else None)
               for d, p in con.execute(text("SELECT dados, planta FROM orcamentos ORDER BY numero"))]
        proj = con.execute(text("SELECT dados, planta FROM projetos WHERE numero = 1")).one()
        antiga = con.execute(text("SELECT planta FROM projetos WHERE numero = 2")).scalar()
    assert orc[0] == ({"tipo": "planta", "itens": [1]}, planta)
    assert orc[1] == ({"tipo": "rapido"}, None) and orc[2] == ({"tipo": "rapido"}, None)
    # a cópia igual à do orçamento sai do projeto (ele passa a ler a do orçamento)
    assert json.loads(proj[0]) == {"producao": []} and proj[1] is None
    assert json.loads(antiga) == {"linhas": [], "antiga": True}  # diferente da do orçamento: a cópia fica

    command.downgrade(cfg, "0008")
    with engine.connect() as con:
        assert json.loads(con.execute(text("SELECT dados FROM orcamentos WHERE numero = 1")).scalar())["planta"] == planta
        assert json.loads(con.execute(text("SELECT dados FROM projetos WHERE numero = 1")).scalar())["planta"] == planta


def test_fabricas_de_antes_da_cobranca_ficam_isentas(tmp_path):
    url = f"sqlite:///{tmp_path}/assinatura.db"
    cfg = _cfg(url)
    command.upgrade(cfg, "0009")
    engine = create_engine(url)
    with engine.begin() as con:
        con.execute(text("INSERT INTO empresas (nome, cnpj, plano, ativa, criado_em) VALUES ('Antiga', '', 'basico', 1, :t)"),
                    {"t": datetime.now(timezone.utc)})
    command.upgrade(cfg, "head")
    with engine.connect() as con:
        assert con.execute(text("SELECT assinatura, teste_ate FROM empresas")).one() == ("isenta", None)
    command.downgrade(cfg, "0009")
    assert "assinatura" not in {c["name"] for c in inspect(create_engine(url)).get_columns("empresas")}


def test_clientes_existentes_ganham_os_campos_de_busca(tmp_path):
    url = f"sqlite:///{tmp_path}/busca.db"
    cfg = _cfg(url)
    command.upgrade(cfg, "0010")
    engine = create_engine(url)
    agora = datetime.now(timezone.utc)
    with engine.begin() as con:
        con.execute(text("INSERT INTO empresas (nome, cnpj, plano, ativa, criado_em, assinatura) VALUES ('F', '', 'basico', 1, :t, 'isenta')"),
                    {"t": agora})
        con.execute(text("INSERT INTO clientes (empresa_id, nome, telefone, email, cidade, observacoes, criado_em) VALUES "
                         "(1, '  JOSÉ  da Conceição ', '(16) 3333-4444', '', 'Ribeirão Preto', '', :t)"), {"t": agora})
    command.upgrade(cfg, "head")
    with engine.connect() as con:
        assert con.execute(text("SELECT nome_busca, cidade_busca, telefone_digitos FROM clientes")).one() == (
            "jose da conceicao", "ribeirao preto", "1633334444")
    command.downgrade(cfg, "0010")
    assert "nome_busca" not in {c["name"] for c in inspect(create_engine(url)).get_columns("clientes")}
