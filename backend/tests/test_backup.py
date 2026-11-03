"""Backup do banco inteiro: o que importa é a volta, então todo teste restaura e confere."""

import os
import zipfile

import pytest
from sqlalchemy import create_engine, func, select

from app import backup
from app.db import Base, engine
from app.models import Empresa, Entrega, Orcamento, Projeto

from test_logistica import _entrega, _fabrica_com_projetos
from test_projetos import PNG


def _banco_vazio(tmp_path, nome="restaurado.db"):
    return create_engine(f"sqlite:///{tmp_path / nome}")


def _contagem(motor):
    with motor.connect() as conn:
        return {t.name: conn.execute(select(func.count()).select_from(t)).scalar() for t in Base.metadata.sorted_tables}


@pytest.fixture
def fabrica_com_tudo(c, nova_fabrica):
    h, o, projetos = _fabrica_com_projetos(c, nova_fabrica)
    assert c.post("/api/empresa/logo", headers=h, files={"arquivo": ("logo.png", PNG)}).status_code == 200
    e = c.post("/api/entregas", headers=h, json=_entrega(projetos[:1])).json()
    return h, o, e


def test_backup_restaurado_num_banco_novo_traz_tudo_de_volta(tmp_path, fabrica_com_tudo):
    _, o, e = fabrica_com_tudo
    arquivo = tmp_path / "copia.zip"
    manifesto = backup.exportar(arquivo)
    assert manifesto["linhas"] == _contagem(engine)

    novo = _banco_vazio(tmp_path)
    backup.restaurar(arquivo, novo)
    assert _contagem(novo) == _contagem(engine)
    with novo.connect() as conn:
        orc = conn.execute(select(Orcamento).where(Orcamento.id == o["id"])).mappings().one()
        empresa = conn.execute(select(Empresa).where(Empresa.id == orc["empresa_id"])).mappings().one()
        entrega = conn.execute(select(Entrega).where(Entrega.id == e["id"])).mappings().one()
    with engine.connect() as conn:
        original = conn.execute(select(Orcamento).where(Orcamento.id == o["id"])).mappings().one()
    assert orc["dados"] == original["dados"] and orc["criado_em"].replace(tzinfo=None) == original["criado_em"].replace(tzinfo=None)
    assert empresa["logo"] == PNG  # binário volta byte a byte
    assert str(entrega["data"]) == "2026-11-03"


def test_banco_restaurado_continua_funcionando(tmp_path, fabrica_com_tudo):
    arquivo = tmp_path / "copia.zip"
    backup.exportar(arquivo)
    novo = _banco_vazio(tmp_path)
    backup.restaurar(arquivo, novo)
    # novos registros recebem ids depois dos restaurados, sem colidir
    with novo.begin() as conn:
        maior = conn.execute(select(func.max(Projeto.id))).scalar()
        empresa_id, orcamento_id = conn.execute(select(Projeto.empresa_id, Projeto.orcamento_id)).first()
        novo_id = conn.execute(Projeto.__table__.insert().values(
            empresa_id=empresa_id, numero=999, orcamento_id=orcamento_id, status="emitido", area_m2=1,
            paineis=[], dados={}, observacoes="")).inserted_primary_key[0]
    assert novo_id > maior


def test_restaurar_nao_apaga_dados_sem_pedir(tmp_path, fabrica_com_tudo):
    arquivo = tmp_path / "copia.zip"
    backup.exportar(arquivo)
    novo = _banco_vazio(tmp_path)
    backup.restaurar(arquivo, novo)
    with pytest.raises(backup.ErroBackup, match="já tem dados"):
        backup.restaurar(arquivo, novo)
    backup.restaurar(arquivo, novo, apagar_dados_atuais=True)
    assert _contagem(novo) == _contagem(engine)


def test_arquivo_de_backup_estragado_da_erro_claro(tmp_path):
    ruim = tmp_path / "ruim.zip"
    ruim.write_bytes(b"isto nao e um zip")
    with pytest.raises(backup.ErroBackup, match="inválido"):
        backup.restaurar(ruim, _banco_vazio(tmp_path))
    sem_manifesto = tmp_path / "sem.zip"
    with zipfile.ZipFile(sem_manifesto, "w") as zf:
        zf.writestr("tabelas/empresas.jsonl", "")
    with pytest.raises(backup.ErroBackup):
        backup.ler_manifesto(sem_manifesto)


def test_guarda_so_os_ultimos_e_nao_repete_no_mesmo_dia(tmp_path):
    pasta = tmp_path / "backups"
    for i in range(4):
        (pasta).mkdir(exist_ok=True)
        antigo = pasta / f"lajecad-2026010{i + 1}-030000.zip"
        antigo.write_bytes(b"x")
        os.utime(antigo, (1_700_000_000 + i, 1_700_000_000 + i))
    feito = backup.backup_se_precisar(pasta)  # os antigos têm mais de um dia: faz
    assert feito is not None and feito.exists()
    assert backup.backup_se_precisar(pasta) is None  # acabou de fazer: não repete
    backup.fazer_backup(pasta, guardar=3)
    nomes = [a["nome"] for a in backup.listar(pasta)]
    assert len(nomes) == 3 and nomes[0] > nomes[-1]  # ficam os mais novos
    assert "lajecad-20260101-030000.zip" not in nomes


def test_backups_so_para_o_administrador(c, admin, nova_fabrica):
    _, dono, _ = nova_fabrica()
    assert c.get("/api/admin/backups", headers=dono).status_code == 403
    assert c.post("/api/admin/backups", headers=dono).status_code == 403

    novo = c.post("/api/admin/backups", headers=admin).json()
    lista = c.get("/api/admin/backups", headers=admin).json()
    assert novo["nome"] in [a["nome"] for a in lista["arquivos"]]
    r = c.get(f"/api/admin/backups/{novo['nome']}", headers=admin)
    assert r.status_code == 200 and r.content[:2] == b"PK"
    assert c.get(f"/api/admin/backups/{novo['nome']}", headers=dono).status_code == 403
    # só nomes gerados pelo app: nada de caminho vindo da tela
    for nome in ["..%2F..%2Fapp%2Fconfig.py", "lajecad-1.zip", "config.py"]:
        assert c.get(f"/api/admin/backups/{nome}", headers=admin).status_code == 404


@pytest.mark.skipif(not os.getenv("TEST_PG_RESTAURAR_URL"), reason="defina TEST_PG_RESTAURAR_URL (banco Postgres vazio)")
def test_restaura_no_postgres_e_os_ids_continuam(tmp_path, fabrica_com_tudo):
    arquivo = tmp_path / "copia.zip"
    backup.exportar(arquivo)
    pg = create_engine(os.environ["TEST_PG_RESTAURAR_URL"].replace("postgresql://", "postgresql+psycopg://", 1))
    backup.restaurar(arquivo, pg, apagar_dados_atuais=True)
    assert _contagem(pg) == _contagem(engine)
    with pg.begin() as conn:
        maior = conn.execute(select(func.max(Projeto.id))).scalar()
        empresa_id, orcamento_id = conn.execute(select(Projeto.empresa_id, Projeto.orcamento_id)).first()
        novo_id = conn.execute(Projeto.__table__.insert().values(
            empresa_id=empresa_id, numero=999, orcamento_id=orcamento_id, status="emitido", area_m2=1,
            paineis=[], dados={}, observacoes="")).inserted_primary_key[0]
    assert novo_id > maior


def test_backup_e_uma_foto_de_um_instante_so(tmp_path, monkeypatch):
    # bug: no PostgreSQL cada tabela era lida num momento diferente; uma fábrica e um usuário criados
    # no meio da cópia faziam o usuário entrar sem a fábrica, e a restauração falhava na chave estrangeira
    if engine.dialect.name != "postgresql":
        pytest.skip("o SQLite já lê tudo num instante só; o problema é do PostgreSQL")
    from sqlalchemy import text

    tabelas = backup._tabelas()
    assert [t.name for t in tabelas].index("empresas") < [t.name for t in tabelas].index("usuarios")

    def no_meio():
        for t in tabelas:
            yield t
            if t.name == "empresas":  # já copiou as fábricas: alguém cadastra uma nova agora
                with engine.begin() as outra:
                    eid = outra.execute(text("INSERT INTO empresas (nome, cnpj, plano, ativa, criado_em, assinatura)"
                                             " VALUES ('No Meio', '', 'basico', true, now(), 'teste') RETURNING id")).scalar()
                    outra.execute(text("INSERT INTO usuarios (empresa_id, nome, email, papel, ativo, superadmin,"
                                       " token_versao, criado_em) VALUES (:e, 'X', :m, 'dono', true, false, 0, now())"),
                                  {"e": eid, "m": f"meio-{eid}@teste.com.br"})

    monkeypatch.setattr(backup, "_tabelas", no_meio)
    destino = tmp_path / "meio.zip"
    backup.exportar(destino)
    with zipfile.ZipFile(destino) as zf:
        import json
        empresas = {json.loads(l)["id"] for l in zf.read("tabelas/empresas.jsonl").splitlines()}
        donos = {json.loads(l)["empresa_id"] for l in zf.read("tabelas/usuarios.jsonl").splitlines()}
    assert donos - {None} <= empresas
