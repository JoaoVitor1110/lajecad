"""Configuração dos testes. Por padrão usa SQLite temporário; para testar no PostgreSQL:

    TEST_DATABASE_URL=postgresql://usuario:senha@localhost:5432/banco_vazio pytest
"""

import os
import tempfile
import uuid

os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/teste.db")
os.environ["ADMIN_EMAIL"] = "suporte@lajecad.com.br"
os.environ["ADMIN_PASSWORD"] = "senha-do-suporte"
os.environ["SECRET_KEY"] = "chave-de-teste-com-pelo-menos-32-caracteres"
os.environ["PERMITIR_CADASTRO"] = "true"
os.environ["BACKUP_AUTOMATICO"] = "false"
os.environ["BACKUP_DIR"] = tempfile.mkdtemp()

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.auth import limite_esqueci_email, limite_esqueci_ip, limite_login, limite_login_email  # noqa: E402
from app.main import app  # noqa: E402

SENHA = "senha-forte-123"


@pytest.fixture(scope="session")
def c():
    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture(autouse=True)
def _libera_login():
    limite_login._falhas.clear()
    limite_login._bloqueado_ate.clear()
    limite_login_email._falhas.clear()
    limite_login_email._bloqueado_ate.clear()
    limite_esqueci_email._pedidos.clear()
    limite_esqueci_ip._pedidos.clear()


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def entrar(c, email: str, senha: str = SENHA) -> dict:
    r = c.post("/api/auth/login", json={"email": email, "senha": senha})
    assert r.status_code == 200, r.text
    return auth(r.json()["token"])


@pytest.fixture
def admin(c) -> dict:
    return entrar(c, "suporte@lajecad.com.br", "senha-do-suporte")


def email_unico(prefixo: str = "pessoa") -> str:
    return f"{prefixo}-{uuid.uuid4().hex[:8]}@teste.com.br"


def aceitar(c, token: str, senha: str = SENHA) -> dict:
    r = c.post("/api/auth/definir-senha", json={"token": token, "senha": senha})
    assert r.status_code == 200, r.text
    return auth(r.json()["token"])


@pytest.fixture
def nova_fabrica(c, admin):
    """Cria uma fábrica pelo administrador e devolve (empresa, headers do dono, e-mail do dono)."""

    def criar(nome: str = "Fábrica Teste", plano: str = "basico"):
        email = email_unico("dono")
        r = c.post("/api/admin/empresas", headers=admin,
                   json={"nome": nome, "plano": plano, "dono_nome": "Dono", "dono_email": email})
        assert r.status_code == 200, r.text
        return r.json()["empresa"], aceitar(c, r.json()["token"]), email

    return criar
