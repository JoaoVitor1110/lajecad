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
