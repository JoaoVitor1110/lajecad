"""Histórico: cada mudança deixa um registro (quem, o quê, quando), e mudança recusada não deixa."""

from conftest import aceitar, email_unico
from test_logistica import _entrega
from test_projetos import _rapido


def _tempo(c, h, entidade, eid):
    r = c.get(f"/api/historico/{entidade}/{eid}", headers=h)
    assert r.status_code == 200, r.text
    return list(reversed(r.json()))  # do mais antigo para o mais novo


def test_vida_inteira_do_orcamento_fica_registrada(c, nova_fabrica):
    _, h, _ = nova_fabrica(plano="fabrica")
    o = _rapido(c, h, [("Sala", 4, 5), ("Quarto", 3, 4)])
    c.put(f"/api/orcamentos/{o['id']}", headers=h, json={**{k: o[k] for k in ("cliente", "obra", "cidade", "telefone")},
                                                       "status": "rascunho", "area_m2": o["area_m2"], "total": 6000,
                                                       "dados": o["dados"]})
    c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
    p = c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C1"]}).json()
    e = c.post("/api/entregas", headers=h, json=_entrega([p])).json()
    c.patch(f"/api/entregas/{e['id']}/status", headers=h, json={"status": "entregue", "recebido_por": "Seu Zé"})

    orc = _tempo(c, h, "orcamento", o["id"])
    assert [x["acao"] for x in orc] == ["criou", "editou", "situacao", "emitiu_projeto"]
    assert "R$ 5.000,00 → R$ 6.000,00" in orc[1]["resumo"]
    assert orc[2]["resumo"] == "Mudou a situação: Rascunho → Aprovado"
    assert all(x["usuario"] == "Dono" for x in orc)
    assert [x["acao"] for x in _tempo(c, h, "projeto", p["id"])] == ["emitiu", "programou_entrega", "entrega"]
    ent = _tempo(c, h, "entrega", e["id"])
    assert [x["acao"] for x in ent] == ["programou", "situacao"]
    assert "recebido por Seu Zé" in ent[1]["resumo"]


def test_mudanca_recusada_nao_deixa_registro(c, nova_fabrica):
    _, h, _ = nova_fabrica(plano="fabrica")
    o = _rapido(c, h, [("Sala", 4, 5)])
    c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
    c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C1"]})
    antes = len(_tempo(c, h, "orcamento", o["id"]))
    # com projeto ativo, a situação não muda e a edição é recusada
    assert c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "perdido"}).status_code == 409
    assert c.put(f"/api/orcamentos/{o['id']}", headers=h, json={"cliente": "X", "dados": {}}).status_code == 409
    assert len(_tempo(c, h, "orcamento", o["id"])) == antes
    # salvar sem mudar nada também não registra
    c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
    assert len(_tempo(c, h, "orcamento", o["id"])) == antes


def test_historico_e_separado_por_fabrica(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    _, outra, _ = nova_fabrica("Outra")
    o = _rapido(c, h, [("Sala", 4, 5)])
    assert c.get(f"/api/historico/orcamento/{o['id']}", headers=outra).json() == []
    assert all(e["entidade_id"] != o["id"] or e["entidade"] != "orcamento"
               for e in c.get("/api/historico", headers=outra).json())


def test_atividade_da_fabrica_so_para_dono_e_gerente(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    vendedor = aceitar(c, c.post("/api/usuarios/convites", headers=h,
                                 json={"nome": "Vendedor Vitor", "email": email_unico(), "papel": "vendedor"}).json()["token"])
    o = _rapido(c, vendedor, [("Sala", 4, 5)])
    assert c.get("/api/historico", headers=vendedor).status_code == 403
    # o vendedor vê a linha do tempo do orçamento, com o nome dele
    assert _tempo(c, vendedor, "orcamento", o["id"])[0]["usuario"] == "Vendedor Vitor"
    atividade = c.get("/api/historico", headers=h).json()
    assert atividade[0]["acao"] == "criou" and atividade[0]["entidade"] == "orcamento"
    assert any(e["acao"] == "convidou" for e in atividade)
    # paginação: os mais antigos que o último da página
    mais = c.get("/api/historico", headers=h, params={"antes_de": atividade[0]["id"]}).json()
    assert all(e["id"] < atividade[0]["id"] for e in mais)


def test_mudanca_de_preco_e_de_configuracao_fica_registrada(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    s = c.get("/api/sistemas", headers=h).json()[0]
    sid = s.pop("id")
    c.put(f"/api/sistemas/{sid}", headers=h, json={**s, "preco_vigota_m": s["preco_vigota_m"] + 1})
    evento = _tempo(c, h, "sistema", sid)[-1]
    assert evento["acao"] == "editou" and "Alterou os preços" in evento["resumo"] and "vigota" in evento["resumo"]
    cfg = c.get("/api/configuracao", headers=h).json()
    cfg["precos"]["frete_km"] = cfg["precos"]["frete_km"] + 1
    c.put("/api/configuracao", headers=h, json=cfg)
    ultimo = c.get("/api/historico", headers=h, params={"entidade": "configuracao"}).json()[0]
    assert ultimo["resumo"] == "Alterou as configurações: preços"
