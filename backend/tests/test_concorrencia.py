"""Dois cliques ao mesmo tempo (bug encontrado na revisão de código). Só no PostgreSQL, que é onde roda de verdade."""

import threading
import time

import pytest
from fastapi.testclient import TestClient

from app.db import engine
from app.main import app
from test_logistica import _entrega, _fabrica_com_projetos
from test_projetos import _rapido

pytestmark = pytest.mark.skipif(engine.dialect.name != "postgresql", reason="corrida de transações: só no PostgreSQL")


def _ao_mesmo_tempo(*pedidos):
    """Dispara os pedidos em paralelo, cada um com o seu cliente HTTP, e devolve os códigos de resposta."""
    codigos = [None] * len(pedidos)

    def rodar(i, metodo, rota, h, corpo):
        codigos[i] = getattr(TestClient(app), metodo)(rota, headers=h, json=corpo).status_code

    fios = [threading.Thread(target=rodar, args=(i, *p)) for i, p in enumerate(pedidos)]
    for f in fios:
        f.start()
    for f in fios:
        f.join()
    return sorted(codigos)


def _devagar(monkeypatch, modulo, nome):
    """Atrasa a conferência para os dois pedidos passarem por ela antes de qualquer um gravar."""
    original = getattr(modulo, nome)

    def lento(*a, **k):
        r = original(*a, **k)
        time.sleep(0.4)
        return r

    monkeypatch.setattr(modulo, nome, lento)


def test_emitir_o_mesmo_ambiente_duas_vezes_ao_mesmo_tempo_gera_uma_of_so(c, nova_fabrica, monkeypatch):
    # bug: os dois pedidos conferiam "já emitido?" antes de qualquer um gravar e saíam duas OFs da mesma laje
    from app.routers import projetos

    _, h, _ = nova_fabrica(plano="fabrica")
    o = _rapido(c, h, [("Sala", 4, 5)])
    c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
    _devagar(monkeypatch, projetos, "situacao_orcamento")
    corpo = {"orcamento_id": o["id"], "paineis": ["C1"]}
    assert _ao_mesmo_tempo(("post", "/api/projetos", h, corpo), ("post", "/api/projetos", h, corpo)) == [200, 409]
    assert len(c.get("/api/projetos", headers=h).json()) == 1


def test_mesmo_projeto_em_duas_entregas_ao_mesmo_tempo(c, nova_fabrica, monkeypatch):
    # bug: o mesmo projeto podia entrar em duas entregas programadas criadas no mesmo instante
    from app.routers import logistica

    h, _, (p1, _) = _fabrica_com_projetos(c, nova_fabrica)
    _devagar(monkeypatch, logistica, "entrega_do_projeto")
    corpo = _entrega([p1])
    assert _ao_mesmo_tempo(("post", "/api/entregas", h, corpo), ("post", "/api/entregas", h, corpo)) == [200, 409]
    assert len([e for e in c.get("/api/entregas", headers=h).json() if e["status"] == "programada"]) == 1


def test_link_de_senha_aberto_duas_vezes_ao_mesmo_tempo_vale_uma_vez(c, admin, monkeypatch):
    # bug: dois envios do mesmo link no mesmo instante passavam os dois pela conferência "já usado?"
    from app.routers import auth as rotas
    from conftest import email_unico

    r = c.post("/api/admin/empresas", headers=admin, json={"nome": "Fábrica Link", "dono_nome": "Dono",
                                                           "dono_email": email_unico()})
    token = r.json()["token"]
    _devagar(monkeypatch, rotas, "_token_valido")
    codigos = _ao_mesmo_tempo(("post", "/api/auth/definir-senha", {}, {"token": token, "senha": "primeira-senha-1"}),
                              ("post", "/api/auth/definir-senha", {}, {"token": token, "senha": "segunda-senha-2"}))
    assert codigos == [200, 404]
