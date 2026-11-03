"""Assinatura pelo Asaas: 14 dias de teste, assinar, pagar, atrasar, bloquear (só leitura), trocar plano e cancelar."""

from datetime import date, timedelta

import pytest

from app import config
from app.assinatura import hoje
from app.db import SessionLocal
from app.models import Empresa
from asaas_falso import AsaasFalso
from conftest import aceitar, email_unico
from test_projetos import _rapido

TOKEN_WEBHOOK = "token-do-webhook-de-teste"


@pytest.fixture(scope="module")
def falso():
    f = AsaasFalso()
    yield f
    f.fechar()


@pytest.fixture(autouse=True)
def _asaas(falso, monkeypatch):
    monkeypatch.setattr(config, "ASAAS_API_KEY", "chave-de-teste")
    monkeypatch.setattr(config, "ASAAS_URL", falso.url)
    monkeypatch.setattr(config, "ASAAS_WEBHOOK_TOKEN", TOKEN_WEBHOOK)
    falso.falhar = None


def _mudar(empresa_id: int, **campos):
    with SessionLocal() as db:
        e = db.get(Empresa, empresa_id)
        for k, v in campos.items():
            setattr(e, k, v)
        db.commit()


def _empresa(empresa_id: int) -> Empresa:
    with SessionLocal() as db:
        e = db.get(Empresa, empresa_id)
        db.expunge(e)
        return e


def _aviso(c, evento: str, cobranca: dict, token: str = TOKEN_WEBHOOK):
    return c.post("/api/assinatura/webhook", headers={"asaas-access-token": token},
                  json={"id": f"evt_{cobranca['id']}_{evento}", "event": evento, "payment": cobranca})


def _assinar(c, h, plano="basico"):
    r = c.post("/api/assinatura", headers=h, json={"plano": plano, "cpf_cnpj": "11.222.333/0001-81", "forma": "PIX"})
    assert r.status_code == 200, r.text
    return r.json()


def _bloqueada(c, h) -> bool:
    r = c.post("/api/orcamentos", headers=h, json={"cliente": "Teste", "dados": {}, "total": 0, "area_m2": 0})
    assert r.status_code in (200, 402), r.text
    return r.status_code == 402


def test_fabrica_nova_comeca_com_14_dias_de_teste(c, nova_fabrica):
    emp, h, _ = nova_fabrica()
    s = c.get("/api/auth/eu", headers=h).json()["empresa"]["assinatura"]
    assert s["status"] == "teste" and s["liberada"] and s["dias_restantes"] == 14
    assert date.fromisoformat(s["teste_ate"]) == hoje() + timedelta(days=14)
    assert not _bloqueada(c, h)


def test_cadastro_proprio_tambem_ganha_teste(c):
    r = c.post("/api/auth/cadastro", json={"empresa": "Fábrica do Cadastro", "nome": "Dona", "email": email_unico(),
                                           "senha": "senha-forte-123"})
    assert r.status_code == 200, r.text
    assert r.json()["empresa"]["assinatura"]["status"] == "teste"


def test_teste_vencido_vira_so_leitura(c, nova_fabrica):
    emp, h, _ = nova_fabrica()
    o = _rapido(c, h, [("Sala", 4, 5)])
    _mudar(emp["id"], teste_ate=hoje() - timedelta(days=1))
    s = c.get("/api/auth/eu", headers=h).json()["empresa"]["assinatura"]
    assert not s["liberada"] and "teste grátis acabou" in s["aviso"]
    # alterar: 402; ver: continua
    assert _bloqueada(c, h)
    assert c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"}).status_code == 402
    assert c.get(f"/api/orcamentos/{o['id']}", headers=h).status_code == 200
    assert c.get("/api/orcamentos", headers=h).status_code == 200
    # a tela de pagar continua aberta
    assert c.get("/api/assinatura", headers=h).status_code == 200


def test_aviso_nos_ultimos_dias_do_teste(c, nova_fabrica):
    emp, h, _ = nova_fabrica()
    _mudar(emp["id"], teste_ate=hoje() + timedelta(days=2))
    s = c.get("/api/auth/eu", headers=h).json()["empresa"]["assinatura"]
    assert s["liberada"] and "em 2 dias" in s["aviso"]


def test_assinar_no_teste_cobra_so_no_fim_do_teste(c, nova_fabrica, falso):
    emp, h, _ = nova_fabrica()
    r = _assinar(c, h, "profissional")
    e = _empresa(emp["id"])
    assert e.asaas_cliente and e.asaas_assinatura and e.plano == "profissional" and e.assinatura == "teste"
    sub = falso.assinaturas[e.asaas_assinatura]
    assert sub["nextDueDate"] == e.teste_ate.isoformat() and sub["value"] == 1200.0 and sub["billingType"] == "PIX"
    assert sub["externalReference"] == f"empresa-{emp['id']}"
    assert falso.clientes[e.asaas_cliente]["cpfCnpj"] == "11222333000181"
    assert r["link"].startswith("https://sandbox.asaas.com/i/")
    assert r["situacao"]["liberada"] and r["situacao"]["aviso"] is None  # já assinou: sem lembrete do teste
    # não assina duas vezes
    assert c.post("/api/assinatura", headers=h, json={"plano": "basico", "cpf_cnpj": "11222333000181"}).status_code == 409
    faturas = c.get("/api/assinatura", headers=h).json()["faturas"]
    assert len(faturas) == 1 and faturas[0]["valor"] == 1200.0


def test_pagamento_libera_e_atraso_tem_tolerancia(c, nova_fabrica, falso):
    emp, h, _ = nova_fabrica()
    _mudar(emp["id"], teste_ate=hoje() - timedelta(days=1))
    _assinar(c, h)
    e = _empresa(emp["id"])
    assert e.assinatura == "pendente" and _bloqueada(c, h)  # teste acabou: paga a primeira fatura para liberar
    primeira = next(x for x in falso.cobrancas.values() if x["subscription"] == e.asaas_assinatura)
    assert primeira["dueDate"] == hoje().isoformat()

    primeira["status"] = "RECEIVED"
    assert _aviso(c, "PAYMENT_RECEIVED", primeira).status_code == 200
    assert _empresa(emp["id"]).assinatura == "ativa" and not _bloqueada(c, h)
    assert _aviso(c, "PAYMENT_RECEIVED", primeira).status_code == 200  # aviso repetido não muda nada

    vencida = falso.nova_cobranca(e.asaas_assinatura, (hoje() - timedelta(days=3)).isoformat(), 600.0, "OVERDUE")
    _aviso(c, "PAYMENT_OVERDUE", vencida)
    s = c.get("/api/auth/eu", headers=h).json()["empresa"]["assinatura"]
    assert s["status"] == "atrasada" and s["liberada"] and s["dias_restantes"] == config.ASSINATURA_TOLERANCIA_DIAS - 3
    assert not _bloqueada(c, h)
    # passou da tolerância: só leitura
    _mudar(emp["id"], atraso_desde=hoje() - timedelta(days=config.ASSINATURA_TOLERANCIA_DIAS + 1))
    assert _bloqueada(c, h)
    vencida["status"] = "RECEIVED"
    _aviso(c, "PAYMENT_RECEIVED", vencida)
    assert not _bloqueada(c, h) and _empresa(emp["id"]).atraso_desde is None

    tipos = [x["acao"] for x in c.get("/api/historico", headers=h, params={"entidade": "assinatura"}).json()]
    assert tipos.count("payment_received") == 2 and "payment_overdue" in tipos and "assinou" in tipos


def test_aviso_de_atraso_fora_de_ordem_nao_bloqueia(c, nova_fabrica, falso):
    # o Asaas pode entregar o "vencida" depois do "recebida": confere a cobrança antes de marcar atraso
    emp, h, _ = nova_fabrica()
    _assinar(c, h)
    e = _empresa(emp["id"])
    _mudar(emp["id"], assinatura="ativa")
    cobranca = falso.nova_cobranca(e.asaas_assinatura, hoje().isoformat(), 600.0, "RECEIVED")
    _aviso(c, "PAYMENT_OVERDUE", {**cobranca, "status": "OVERDUE"})
    assert _empresa(emp["id"]).assinatura == "ativa"


def test_webhook_exige_token(c, nova_fabrica, falso, monkeypatch):
    emp, h, _ = nova_fabrica()
    _assinar(c, h)
    e = _empresa(emp["id"])
    cobranca = next(x for x in falso.cobrancas.values() if x["subscription"] == e.asaas_assinatura)
    assert _aviso(c, "PAYMENT_RECEIVED", cobranca, token="errado").status_code == 401
    assert c.post("/api/assinatura/webhook", json={"event": "PAYMENT_RECEIVED", "payment": cobranca}).status_code == 401
    assert _empresa(emp["id"]).assinatura == "teste"
    # sem token configurado, não aceita aviso nenhum
    monkeypatch.setattr(config, "ASAAS_WEBHOOK_TOKEN", "")
    assert _aviso(c, "PAYMENT_RECEIVED", cobranca, token="").status_code == 503
    # assinatura que não é de ninguém: 200 (o Asaas não fica reenviando) e nada muda
    monkeypatch.setattr(config, "ASAAS_WEBHOOK_TOKEN", TOKEN_WEBHOOK)
    assert _aviso(c, "PAYMENT_RECEIVED", {**cobranca, "subscription": "sub_de_outro"}).json()["ignorado"]


def test_trocar_plano_atualiza_valor_e_respeita_usuarios(c, nova_fabrica, falso):
    emp, h, _ = nova_fabrica(plano="profissional")
    _assinar(c, h, "profissional")
    for i in range(2):
        aceitar(c, c.post("/api/usuarios/convites", headers=h,
                          json={"nome": f"Pessoa {i}", "email": email_unico(), "papel": "vendedor"}).json()["token"])
    r = c.post("/api/assinatura/plano", headers=h, json={"plano": "basico"})
    assert r.status_code == 409 and "3" in r.json()["detail"]  # 3 usuários ativos, básico permite 2
    assert c.post("/api/assinatura/plano", headers=h, json={"plano": "fabrica"}).status_code == 200
    e = _empresa(emp["id"])
    assert e.plano == "fabrica" and falso.assinaturas[e.asaas_assinatura]["value"] == 2000.0
    assert all(x["value"] == 2000.0 for x in falso.cobrancas.values() if x["subscription"] == e.asaas_assinatura)


def test_cancelar_no_teste_mantem_o_teste(c, nova_fabrica, falso):
    emp, h, _ = nova_fabrica()
    _assinar(c, h)
    sub = _empresa(emp["id"]).asaas_assinatura
    assert c.delete("/api/assinatura", headers=h).status_code == 200
    e = _empresa(emp["id"])
    assert falso.assinaturas[sub]["status"] == "DELETED" and e.asaas_assinatura is None and e.assinatura == "teste"
    # e pode assinar de novo, reaproveitando o cliente no Asaas
    clientes = len(falso.clientes)
    _assinar(c, h)
    assert len(falso.clientes) == clientes


def test_cancelar_assinatura_paga_usa_ate_o_fim_do_mes(c, nova_fabrica, falso):
    emp, h, _ = nova_fabrica()
    _assinar(c, h)
    e = _empresa(emp["id"])
    pago = hoje() - timedelta(days=10)
    for x in falso.cobrancas.values():
        if x["subscription"] == e.asaas_assinatura:
            x.update(status="RECEIVED", dueDate=pago.isoformat())
    _mudar(emp["id"], assinatura="ativa")
    s = c.delete("/api/assinatura", headers=h).json()["situacao"]
    e = _empresa(emp["id"])
    assert e.assinatura == "cancelada" and e.acesso_ate > hoje() and s["liberada"]
    assert (e.acesso_ate - pago).days in range(27, 31)
    # um aviso atrasado da assinatura antiga não reativa nada
    _aviso(c, "PAYMENT_RECEIVED", {"id": "pay_x", "subscription": "sub_antiga", "value": 600})
    assert _empresa(emp["id"]).assinatura == "cancelada"
    # passou o período: só leitura
    _mudar(emp["id"], acesso_ate=hoje() - timedelta(days=1))
    assert _bloqueada(c, h)


def test_erro_do_asaas_vira_mensagem(c, nova_fabrica, falso):
    emp, h, _ = nova_fabrica()
    falso.falhar = "/customers"
    r = c.post("/api/assinatura", headers=h, json={"plano": "basico", "cpf_cnpj": "11222333000181"})
    assert r.status_code == 502 and "CPF/CNPJ inválido" in r.json()["detail"]
    assert _empresa(emp["id"]).asaas_assinatura is None
    assert c.post("/api/assinatura", headers=h, json={"plano": "basico", "cpf_cnpj": "123"}).status_code == 422


def test_sem_asaas_configurado(c, nova_fabrica, monkeypatch):
    _, h, _ = nova_fabrica()
    monkeypatch.setattr(config, "ASAAS_API_KEY", "")
    assert c.get("/api/assinatura", headers=h).json()["cobranca_disponivel"] is False
    assert c.post("/api/assinatura", headers=h, json={"plano": "basico", "cpf_cnpj": "11222333000181"}).status_code == 503


def test_so_o_dono_gerencia_a_assinatura(c, nova_fabrica):
    _, h, _ = nova_fabrica(plano="fabrica")
    gerente = aceitar(c, c.post("/api/usuarios/convites", headers=h,
                                json={"nome": "Gerente", "email": email_unico(), "papel": "gerente"}).json()["token"])
    assert c.get("/api/assinatura", headers=gerente).status_code == 403
    assert c.post("/api/assinatura/plano", headers=gerente, json={"plano": "basico"}).status_code == 403


def test_isenta_e_suporte_nunca_bloqueiam(c, admin, nova_fabrica):
    r = c.post("/api/admin/empresas", headers=admin, json={"nome": "Fundadora", "dono_nome": "Dono",
                                                           "dono_email": email_unico(), "isenta": True})
    h = aceitar(c, r.json()["token"])
    assert r.json()["empresa"]["assinatura"]["status"] == "isenta" and not _bloqueada(c, h)
    assert c.post("/api/assinatura", headers=h, json={"plano": "basico", "cpf_cnpj": "11222333000181"}).status_code == 409
    # o suporte entra numa fábrica bloqueada e consegue mexer (para ajudar)
    emp, hb, _ = nova_fabrica()
    _mudar(emp["id"], teste_ate=hoje() - timedelta(days=1))
    assert _bloqueada(c, hb)
    suporte = {"Authorization": "Bearer " + c.post(f"/api/admin/empresas/{emp['id']}/acessar", headers=admin).json()["token"]}
    assert not _bloqueada(c, suporte)
    # e pode isentar ou dar mais dias de teste
    novo = (hoje() + timedelta(days=7)).isoformat()
    r = c.patch(f"/api/admin/empresas/{emp['id']}", headers=admin, json={"assinatura": "teste", "teste_ate": novo})
    assert r.status_code == 200 and r.json()["assinatura"]["teste_ate"] == novo and not _bloqueada(c, hb)
    assert c.patch(f"/api/admin/empresas/{emp['id']}", headers=admin, json={"assinatura": "teste"}).status_code == 422


def test_webhook_so_mexe_na_fabrica_da_assinatura(c, nova_fabrica, falso):
    a, ha, _ = nova_fabrica("Fábrica A")
    b, hb, _ = nova_fabrica("Fábrica B")
    _assinar(c, ha)
    _assinar(c, hb)
    _mudar(a["id"], assinatura="ativa")
    _mudar(b["id"], assinatura="ativa")
    sub_a = _empresa(a["id"]).asaas_assinatura
    vencida = falso.nova_cobranca(sub_a, hoje().isoformat(), 600.0, "OVERDUE")
    _aviso(c, "PAYMENT_OVERDUE", vencida)
    assert _empresa(a["id"]).assinatura == "atrasada" and _empresa(b["id"]).assinatura == "ativa"
    assert c.get("/api/historico", headers=hb, params={"entidade": "assinatura"}).json()[0]["acao"] == "assinou"


def test_isentar_para_de_cobrar_no_asaas(c, admin, nova_fabrica, falso):
    emp, h, _ = nova_fabrica()
    _assinar(c, h)
    sub = _empresa(emp["id"]).asaas_assinatura
    r = c.patch(f"/api/admin/empresas/{emp['id']}", headers=admin, json={"assinatura": "isenta"})
    assert r.status_code == 200 and r.json()["assinatura"]["status"] == "isenta"
    e = _empresa(emp["id"])
    assert falso.assinaturas[sub]["status"] == "DELETED" and e.asaas_assinatura is None and e.teste_ate is None
