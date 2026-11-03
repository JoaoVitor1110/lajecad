"""O app não sobe em produção com a chave secreta publicada no GitHub ou com a senha padrão do administrador."""

import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import SECRET_KEY_PADRAO, problemas_de_seguranca

PG = "postgresql+psycopg://u:s@db:5432/lajes"
CHAVE_BOA = "k" * 48


def test_producao_com_chave_padrao_e_recusada():
    # bug: com SECRET_KEY padrão o app só avisava no log e subia; a chave está no GitHub, então dava para forjar o
    # login de qualquer usuário, inclusive do administrador
    problemas = problemas_de_seguranca(PG, SECRET_KEY_PADRAO, "senha-forte-123")
    assert len(problemas) == 1 and "SECRET_KEY" in problemas[0]


@pytest.mark.parametrize("chave,senha,esperado", [
    ("curta", "senha-forte-123", ["SECRET_KEY"]),
    (CHAVE_BOA, "admin", ["ADMIN_PASSWORD"]),
    (CHAVE_BOA, "1234", ["ADMIN_PASSWORD"]),
    (SECRET_KEY_PADRAO, "admin", ["SECRET_KEY", "ADMIN_PASSWORD"]),
    (CHAVE_BOA, "senha-forte-123", []),
])
def test_regras_da_configuracao(chave, senha, esperado):
    problemas = problemas_de_seguranca(PG, chave, senha)
    assert [p.split(" ")[0] for p in problemas] == esperado


def test_sqlite_de_desenvolvimento_nao_exige_nada():
    assert problemas_de_seguranca("sqlite:///dev.db", SECRET_KEY_PADRAO, "admin") == []


def test_app_nao_sobe_com_configuracao_insegura(monkeypatch):
    monkeypatch.setattr(main, "problemas_de_seguranca", lambda: ["SECRET_KEY está com o valor padrão"])
    monkeypatch.setattr(main, "MODO_DESENVOLVIMENTO", False)
    with pytest.raises(RuntimeError, match="Configuração insegura"):
        with TestClient(main.app):
            pass


def test_modo_desenvolvimento_libera_para_o_docker_compose(monkeypatch):
    monkeypatch.setattr(main, "problemas_de_seguranca", lambda: ["SECRET_KEY está com o valor padrão"])
    monkeypatch.setattr(main, "MODO_DESENVOLVIMENTO", True)
    with TestClient(main.app) as c:
        assert c.get("/api/saude").json()["ok"]
