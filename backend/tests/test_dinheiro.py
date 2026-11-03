"""Dinheiro: total e preços gravados em decimal exato e arredondados como no caixa."""

from sqlalchemy import Float, Numeric, inspect

from app.db import engine
from app.models import Orcamento, SistemaLaje


def _orcar(c, h, total):
    return c.post("/api/orcamentos", headers=h, json={"cliente": "Cliente", "total": total, "dados": {}}).json()


def test_total_sai_em_centavos_certos(c, nova_fabrica):
    # bug: total em Float gravava e devolvia 0.30000000000000004 e arredondava 1,005 para baixo
    _, h, _ = nova_fabrica()
    assert _orcar(c, h, 0.1 + 0.2)["total"] == 0.3
    o = _orcar(c, h, 1.005)
    assert c.get(f"/api/orcamentos/{o['id']}", headers=h).json()["total"] == 1.01
    assert _orcar(c, h, 1234.565)["total"] == 1234.57


def test_soma_de_muitos_orcamentos_no_painel_fecha_no_centavo(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    for _ in range(30):
        o = _orcar(c, h, 0.1)
        c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
    assert c.get("/api/painel", headers=h, params={"dias": 30}).json()["kpis"]["vendido"] == 3.0


def test_preco_do_sistema_guarda_ate_4_casas(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    s = c.get("/api/sistemas", headers=h).json()[0]
    sid = s.pop("id")
    r = c.put(f"/api/sistemas/{sid}", headers=h, json={**s, "preco_vigota_m": 11.12345, "preco_bloco_un": 0.1 + 0.2})
    assert r.json()["preco_vigota_m"] == 11.1235 and r.json()["preco_bloco_un"] == 0.3


def test_colunas_de_dinheiro_sao_decimais():
    for tabela, coluna in [(Orcamento, "total"), (SistemaLaje, "preco_vigota_m"), (SistemaLaje, "preco_bloco_un")]:
        tipo = tabela.__table__.c[coluna].type
        assert isinstance(tipo, Numeric) and not isinstance(tipo, Float)  # Float também é Numeric no SQLAlchemy
    if engine.dialect.name == "postgresql":
        tipos = {c["name"]: c["type"] for c in inspect(engine).get_columns("orcamentos")}
        assert str(tipos["total"]).startswith("NUMERIC")
