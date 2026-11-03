"""Cadastro de clientes: criado sozinho a partir dos orçamentos, com histórico e separado por fábrica."""

import json
from datetime import datetime, timezone

from alembic import command
from sqlalchemy import create_engine, inspect, text

from conftest import aceitar, email_unico
from test_logistica import _entrega
from test_migracoes import _cfg
from test_projetos import _rapido


def _orcar(c, h, cliente, telefone="", cidade="", **extra):
    corpo = {"cliente": cliente, "telefone": telefone, "cidade": cidade, "total": 1000, "area_m2": 10, "dados": {}, **extra}
    r = c.post("/api/orcamentos", headers=h, json=corpo)
    assert r.status_code == 200, r.text
    return r.json()


def test_orcamentos_do_mesmo_cliente_ficam_juntos(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    a = _orcar(c, h, "José da Silva", "(16) 99812-4410", "Franca - SP")
    b = _orcar(c, h, "  jose DA silva ", "16 998124410")  # mesmo nome sem acento e espaços, mesmo telefone
    sem_tel = _orcar(c, h, "José da Silva")  # sem telefone: basta o nome
    outro = _orcar(c, h, "José da Silva", "(11) 91111-2222")  # homônimo com outro telefone
    assert a["cliente_id"] == b["cliente_id"] == sem_tel["cliente_id"]
    assert outro["cliente_id"] != a["cliente_id"]
    lista = c.get("/api/clientes", headers=h).json()
    jose = next(x for x in lista if x["id"] == a["cliente_id"])
    assert jose["orcamentos"] == 3 and jose["cidade"] == "Franca - SP"


def test_cliente_escolhido_na_lista_vale_mesmo_com_nome_digitado_diferente(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    cli = c.post("/api/clientes", headers=h, json={"nome": "Construtora Alfa Ltda", "telefone": "(16) 3333-4444"}).json()
    o = _orcar(c, h, "Construtora Alfa", cliente_id=cli["id"])
    assert o["cliente_id"] == cli["id"]
    # editar o orçamento trocando para outro cliente da lista
    novo = c.post("/api/clientes", headers=h, json={"nome": "Beta Engenharia"}).json()
    r = c.put(f"/api/orcamentos/{o['id']}", headers=h, json={"cliente": "Beta Engenharia", "total": 1, "dados": {},
                                                             "cliente_id": novo["id"]})
    assert r.json()["cliente_id"] == novo["id"]


def test_cliente_de_outra_fabrica_nao_e_aceito(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    _, outra, _ = nova_fabrica("Outra")
    alheio = c.post("/api/clientes", headers=outra, json={"nome": "Cliente da Outra"}).json()
    o = _orcar(c, h, "Cliente da Outra", cliente_id=alheio["id"])
    assert o["cliente_id"] != alheio["id"]  # vira um cliente próprio, não o da outra fábrica
    assert c.get(f"/api/clientes/{alheio['id']}", headers=h).status_code == 404
    assert c.put(f"/api/clientes/{alheio['id']}", headers=h, json={"nome": "X"}).status_code == 404
    assert alheio["id"] not in [x["id"] for x in c.get("/api/clientes", headers=h).json()]


def test_busca_por_nome_cidade_e_telefone(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    _orcar(c, h, "Antônio Pereira", "(16) 99777-1234", "Ribeirão Preto - SP")
    _orcar(c, h, "Maria Souza", "(11) 95555-0000", "São Paulo - SP")
    nomes = lambda q: [x["nome"] for x in c.get("/api/clientes", headers=h, params={"q": q}).json()]
    assert nomes("antonio") == ["Antônio Pereira"]  # sem acento acha com acento
    assert nomes("ribeirao") == ["Antônio Pereira"]
    assert nomes("97771") == ["Antônio Pereira"]
    assert nomes("souza") == ["Maria Souza"]


def test_historico_do_cliente_com_projetos_e_entregas(c, nova_fabrica):
    _, h, _ = nova_fabrica(plano="fabrica")
    o = _rapido(c, h, [("Sala", 4, 5), ("Quarto", 3, 4)])
    c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
    p = c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C1"]}).json()
    e = c.post("/api/entregas", headers=h, json=_entrega([p])).json()
    _orcar(c, h, "Cliente", status="perdido")
    d = c.get(f"/api/clientes/{o['cliente_id']}", headers=h).json()
    assert d["resumo"]["orcamentos"] == 2 and d["resumo"]["aprovados"] == 1 and d["resumo"]["vendido"] == 5000
    assert [x["id"] for x in d["projetos"]] == [p["id"]]
    assert [x["id"] for x in d["entregas"]] == [e["id"]]


def test_visualizador_ve_mas_nao_cadastra(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    visual = aceitar(c, c.post("/api/usuarios/convites", headers=h,
                               json={"nome": "Visual", "email": email_unico(), "papel": "visualizador"}).json()["token"])
    cli = c.post("/api/clientes", headers=h, json={"nome": "Cliente Visto"}).json()
    assert c.get("/api/clientes", headers=visual).status_code == 200
    assert c.get(f"/api/clientes/{cli['id']}", headers=visual).status_code == 200
    assert c.post("/api/clientes", headers=visual, json={"nome": "Novo"}).status_code == 403
    assert c.put(f"/api/clientes/{cli['id']}", headers=visual, json={"nome": "Mudado"}).status_code == 403


def test_migracao_cria_clientes_a_partir_dos_orcamentos(tmp_path):
    url = f"sqlite:///{tmp_path}/antes.db"
    cfg = _cfg(url)
    command.upgrade(cfg, "0005")
    engine = create_engine(url)
    t = datetime(2026, 1, 1, tzinfo=timezone.utc)
    with engine.begin() as con:
        for nome in ("Fábrica A", "Fábrica B"):
            con.execute(text("INSERT INTO empresas (nome, cnpj, plano, ativa, criado_em) VALUES (:n, '', 'basico', 1, :t)"),
                        {"n": nome, "t": t})
        orcamentos = [  # empresa, cliente, telefone, cidade
            (1, "Maria Souza", "(16) 99812-4410", "Franca"), (1, "maria  souza", "16998124410", ""),
            (1, "Maria Souza", "(11) 90000-0000", ""), (1, "  ", "", ""), (2, "Maria Souza", "(16) 99812-4410", ""),
        ]
        for i, (emp, cliente, tel, cidade) in enumerate(orcamentos, start=1):
            con.execute(text(
                "INSERT INTO orcamentos (empresa_id, numero, cliente, obra, cidade, telefone, status, area_m2, total, dados,"
                " resumo, status_em, criado_em, atualizado_em) VALUES (:e, :n, :c, '', :ci, :t, 'rascunho', 1, 1, '{}',"
                " '{}', :d, :d, :d)"), {"e": emp, "n": i, "c": cliente, "ci": cidade, "t": tel, "d": t})

    command.upgrade(cfg, "head")
    with engine.connect() as con:
        clientes = con.execute(text("SELECT empresa_id, nome, telefone FROM clientes ORDER BY empresa_id, id")).all()
        vinculos = [r[0] for r in con.execute(text("SELECT cliente_id FROM orcamentos ORDER BY numero"))]
    assert len(clientes) == 3  # Maria (2 telefones) na A e Maria na B; nome vazio não vira cliente
    assert {r[0] for r in clientes} == {1, 2}
    assert vinculos[0] == vinculos[1] != vinculos[2] and vinculos[3] is None and vinculos[4] not in vinculos[:3]

    command.downgrade(cfg, "0005")
    assert "clientes" not in inspect(engine).get_table_names()
    assert "cliente_id" not in [c["name"] for c in inspect(engine).get_columns("orcamentos")]
    json.dumps(clientes, default=str)
