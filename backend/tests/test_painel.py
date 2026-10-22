from datetime import datetime, timedelta, timezone

from app.db import SessionLocal
from app.models import Orcamento

from conftest import aceitar, email_unico


def _dados(sistema_id: int, nome: str, area: float, vao: float, avisos: list[str]) -> dict:
    return {
        "sistemas": [{"id": sistema_id, "nome": nome}],
        "paginacao": {
            "paineis": [{"id": "A1", "nome": "Sala", "sistema_id": sistema_id,
                         "resultado": {"area_m2": area, "vao_maximo_m": vao, "avisos": avisos,
                                       "vigotas": [{"vao_m": 3.0, "comprimento_m": 3.1, "p1": [0, 0], "p2": [0, 3.1]}] * 10,
                                       "quantitativos": {"vigotas_ml": 30.5, "vigotas_un": 10}}}],
            "producao": [{"sistema_id": sistema_id, "comprimento_m": 3.1, "quantidade": 10}],
        },
    }


def _envelhecer(oid: int, dias: int) -> None:
    with SessionLocal() as db:
        o = db.get(Orcamento, oid)
        o.criado_em = o.status_em = datetime.now(timezone.utc) - timedelta(days=dias)
        db.commit()


def test_painel_soma_vendas_conversao_producao_e_followup(c, nova_fabrica):
    _, dono, _ = nova_fabrica(plano="fabrica")
    vendedor = aceitar(c, c.post("/api/usuarios/convites", headers=dono,
                                 json={"nome": "Rafa", "email": email_unico(), "papel": "vendedor"}).json()["token"])
    h12 = c.get("/api/sistemas", headers=dono).json()[1]

    def orc(h, cliente, total, area, status, avisos=()):
        o = c.post("/api/orcamentos", headers=h, json={
            "cliente": cliente, "total": total, "area_m2": area, "telefone": "(16) 99999-0000",
            "dados": _dados(h12["id"], h12["nome"], area, 4.5 if avisos else 3.0, list(avisos))}).json()
        if status != "rascunho":
            c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": status})
        return o

    a = orc(dono, "A", 10000, 100, "aprovado")
    orc(vendedor, "B", 6000, 50, "aprovado", ["Vão acima de 4.0 m: prever nervura de travamento."])
    orc(vendedor, "C", 4000, 40, "perdido")
    parado = orc(vendedor, "D", 3000, 30, "enviado")
    antigo = orc(dono, "E", 9999, 80, "aprovado")
    _envelhecer(parado["id"], 10)    # enviado há 10 dias: entra no follow-up
    _envelhecer(antigo["id"], 120)   # fora dos últimos 90 dias

    # só o que virou ordem de fabricação entra em "vigotas para produzir"
    assert c.post("/api/projetos", headers=dono, json={"orcamento_id": a["id"], "paineis": ["A1"]}).status_code == 200

    p = c.get("/api/painel?dias=90", headers=dono).json()
    k = p["kpis"]
    assert k["vendido"] == 16000 and k["aprovados"] == 2
    assert k["orcado"] == 23000 and k["orcamentos"] == 4
    assert k["conversao"] == round(2 / 3, 4)
    assert k["ticket_medio"] == 8000 and k["preco_m2"] == round(16000 / 150, 2)
    assert p["periodo"]["agrupamento"] == "semana" and len(p["serie"]) == 13
    assert sum(s["vendido"] for s in p["serie"]) == 16000

    rafa = next(v for v in p["vendedores"] if v["nome"] == "Rafa")
    assert (rafa["orcamentos"], rafa["aprovados"], rafa["perdidos"], rafa["vendido"]) == (3, 1, 1, 6000)

    assert p["sistemas"] == [{"nome": h12["nome"], "area_m2": 150, "vigotas_ml": 61}]
    assert p["producao"][0]["total_un"] == 10 and p["producao"][0]["linhas"] == [{"comprimento_m": 3.1, "quantidade": 10}]
    assert p["tecnico"]["ofs_abertas"] == 1 and p["tecnico"]["projetos_emitidos"] == 1
    # aprovados no total: A (100, emitido), B (50) e E (80, antigo) -> faltam 130 m² virar projeto
    assert p["tecnico"]["saldo_m2"] == 130
    assert p["cota"]["usados"] == 1 and p["cota"]["limite"] is None

    assert [f["cliente"] for f in p["followup"]] == ["D"] and p["followup"][0]["dias"] >= 10
    assert p["tecnico"]["com_avisos"] == 1 and p["avisos"][0]["cliente"] == "B"
    assert p["tecnico"]["vao_max_m"] == 4.5
    assert len(p["recentes"]) == 5

    ano = c.get("/api/painel?dias=365", headers=dono).json()
    assert ano["periodo"]["agrupamento"] == "mes" and len(ano["serie"]) == 12
    assert ano["kpis"]["vendido"] == 25999

    assert c.get("/api/painel?dias=7", headers=dono).status_code == 422


def test_painel_de_fabrica_nova_vem_zerado(c, nova_fabrica):
    _, dono, _ = nova_fabrica()
    p = c.get("/api/painel?dias=30", headers=dono).json()
    assert p["kpis"]["vendido"] == 0 and p["kpis"]["conversao"] is None
    assert p["recentes"] == [] and p["followup"] == [] and len(p["serie"]) == 5
