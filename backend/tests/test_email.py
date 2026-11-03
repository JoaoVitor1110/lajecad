"""E-mail: convites e links de nova senha saem por SMTP; sem SMTP (ou com falha) o link continua na tela."""

import re

import pytest

from app import config
from conftest import email_unico, entrar
from smtp_falso import SmtpFalso, porta_fechada


@pytest.fixture
def smtp(monkeypatch):
    srv = SmtpFalso()
    monkeypatch.setattr(config, "SMTP_HOST", "127.0.0.1")
    monkeypatch.setattr(config, "SMTP_PORT", srv.porta)
    monkeypatch.setattr(config, "SMTP_TLS", False)
    monkeypatch.setattr(config, "SMTP_USUARIO", "lajecad")
    monkeypatch.setattr(config, "SMTP_SENHA", "senha-smtp")
    monkeypatch.setattr(config, "SMTP_REMETENTE", "LajeCAD <nao-responda@lajecad.com.br>")
    monkeypatch.setattr(config, "APP_URL", "https://app.lajecad.com.br")
    yield srv
    srv.fechar()


def _link(msg) -> str:
    return re.search(r"https://\S+", msg.get_content()).group(0)


def test_convite_vai_por_email_com_o_link_certo(c, smtp, nova_fabrica):
    _, h, _ = nova_fabrica("Lajes Bom Jesus")
    email = email_unico("vendedor")
    r = c.post("/api/usuarios/convites", headers=h, json={"nome": "Paulo", "email": email, "papel": "vendedor"}).json()
    assert r["email_enviado"] is True
    recebido = smtp.recebidos[-1]
    assert recebido["para"] == [email] and recebido["login"] == ("lajecad", "senha-smtp")
    msg = recebido["mensagem"]
    assert "Convite" in msg["Subject"] and "Lajes Bom Jesus" in msg["Subject"] and "Paulo" in msg.get_content()
    assert _link(msg) == f"https://app.lajecad.com.br/definir-senha?token={r['token']}"
    # o link do e-mail funciona
    assert c.post("/api/auth/definir-senha", json={"token": r["token"], "senha": "senha-forte-123"}).status_code == 200


def test_esqueci_minha_senha_manda_link_que_funciona(c, smtp, nova_fabrica):
    _, _, email_dono = nova_fabrica()
    r = c.post("/api/auth/esqueci-senha", json={"email": email_dono.upper()})
    assert r.json() == {"ok": True, "email_disponivel": True}
    msg = smtp.recebidos[-1]["mensagem"]
    assert "Nova senha" in msg["Subject"]
    token = _link(msg).split("token=")[1]
    assert c.post("/api/auth/definir-senha", json={"token": token, "senha": "outra-senha-forte-1"}).status_code == 200
    entrar(c, email_dono, "outra-senha-forte-1")


def test_esqueci_nao_revela_quem_tem_cadastro(c, smtp, nova_fabrica):
    antes = len(smtp.recebidos)
    r = c.post("/api/auth/esqueci-senha", json={"email": "ninguem@nao-existe.com.br"})
    assert r.status_code == 200 and r.json() == {"ok": True, "email_disponivel": True}
    assert len(smtp.recebidos) == antes  # mesma resposta, nenhum e-mail


def test_esqueci_tem_limite_por_email(c, smtp, nova_fabrica):
    _, _, email_dono = nova_fabrica()
    for _ in range(5):
        assert c.post("/api/auth/esqueci-senha", json={"email": email_dono}).status_code == 200
    novas_senhas = [m for m in smtp.recebidos if m["para"] == [email_dono] and "Nova senha" in m["mensagem"]["Subject"]]
    assert len(novas_senhas) == 3  # 3 por hora (o convite da criação da fábrica não conta)


def test_usuario_desativado_nao_recebe_link(c, smtp, nova_fabrica):
    _, h, _ = nova_fabrica()
    email = email_unico()
    u = c.post("/api/usuarios/convites", headers=h, json={"nome": "Ex", "email": email, "papel": "vendedor"}).json()["usuario"]
    c.patch(f"/api/usuarios/{u['id']}", headers=h, json={"ativo": False})
    antes = len(smtp.recebidos)
    c.post("/api/auth/esqueci-senha", json={"email": email})
    assert len(smtp.recebidos) == antes


def test_servidor_de_email_fora_do_ar_nao_trava_o_convite(c, smtp, nova_fabrica, monkeypatch):
    monkeypatch.setattr(config, "SMTP_PORT", porta_fechada())
    _, h, _ = nova_fabrica()
    r = c.post("/api/usuarios/convites", headers=h, json={"nome": "Ana", "email": email_unico(), "papel": "vendedor"})
    assert r.status_code == 200 and r.json()["email_enviado"] is False and r.json()["token"]


def test_sem_smtp_tudo_continua_pelo_link(c, nova_fabrica):
    assert c.get("/api/auth/publico").json()["email"] is False
    _, h, email_dono = nova_fabrica()
    r = c.post("/api/usuarios/convites", headers=h, json={"nome": "Ana", "email": email_unico(), "papel": "vendedor"}).json()
    assert r["email_enviado"] is False and r["token"]
    assert c.post("/api/auth/esqueci-senha", json={"email": email_dono}).json() == {"ok": True, "email_disponivel": False}


def test_criar_fabrica_manda_convite_ao_dono(c, smtp, admin):
    email = email_unico("dono")
    r = c.post("/api/admin/empresas", headers=admin,
               json={"nome": "Lajes Nova Era", "plano": "basico", "dono_nome": "Rita", "dono_email": email}).json()
    assert r["email_enviado"] is True and smtp.recebidos[-1]["para"] == [email]


def test_esqueci_sem_app_url_nao_manda_link_para_o_endereco_do_pedido(c, smtp, nova_fabrica, monkeypatch):
    # bug: sem APP_URL o link ia com o endereço pelo qual o pedido chegou; quem pede com outro Host (ou
    # X-Forwarded-Host) fazia o e-mail de nova senha da vítima apontar para o site dele, levando o token junto
    _, _, email_dono = nova_fabrica()
    monkeypatch.setattr(config, "APP_URL", "")
    antes = len(smtp.recebidos)
    r = c.post("/api/auth/esqueci-senha", json={"email": email_dono}, headers={"Host": "site-do-atacante.com"})
    assert r.json() == {"ok": True, "email_disponivel": False}
    assert len(smtp.recebidos) == antes
    assert c.get("/api/auth/publico").json()["email"] is False  # a tela de login não oferece o "esqueci"
