"""Edição de orçamento salvo: muda o conteúdo, mas não o número, o autor nem a data de criação."""

from conftest import aceitar, email_unico
from test_projetos import _rapido


def test_editar_orcamento_mantem_numero_autor_e_data(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    o = _rapido(c, h, [("Sala", 4, 5)])
    novo = {**{k: o[k] for k in ("cliente", "obra", "cidade", "telefone", "status")}, "cliente": "Cliente Corrigido",
            "area_m2": 25.0, "total": 7000.0, "dados": {**o["dados"], "opcoes": {"desconto_pct": 5}}}
    r = c.put(f"/api/orcamentos/{o['id']}", headers=h, json=novo)
    assert r.status_code == 200, r.text
    e = c.get(f"/api/orcamentos/{o['id']}", headers=h).json()
    assert e["cliente"] == "Cliente Corrigido" and e["area_m2"] == 25.0 and e["total"] == 7000.0
    # (o SQLite dos testes devolve a data sem fuso; o PostgreSQL de produção, com)
    assert e["numero"] == o["numero"] and e["autor"] == o["autor"] and e["criado_em"][:19] == o["criado_em"][:19]
    assert e["dados"]["opcoes"] == {"desconto_pct": 5}
    # o resumo do painel acompanha a edição
    lista = c.get("/api/orcamentos", headers=h).json()
    assert next(x for x in lista if x["id"] == o["id"])["cliente"] == "Cliente Corrigido"


def test_nao_edita_orcamento_com_projeto_ativo(c, nova_fabrica):
    _, h, _ = nova_fabrica(plano="fabrica")
    o = _rapido(c, h, [("Sala", 4, 5)])
    c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
    p = c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C1"]}).json()
    corpo = {"cliente": "Outro", "status": "aprovado", "area_m2": 1, "total": 1, "dados": o["dados"]}
    r = c.put(f"/api/orcamentos/{o['id']}", headers=h, json=corpo)
    assert r.status_code == 409 and "projeto" in r.json()["detail"]
    # cancelado o projeto, volta a poder editar
    c.patch(f"/api/projetos/{p['id']}/status", headers=h, json={"status": "cancelado"})
    assert c.put(f"/api/orcamentos/{o['id']}", headers=h, json=corpo).status_code == 200


def test_edicao_respeita_fabrica_e_papel(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    _, outra, _ = nova_fabrica("Outra")
    o = _rapido(c, h, [("Sala", 4, 5)])
    corpo = {"cliente": "Invasor", "area_m2": 1, "total": 1, "dados": {}}
    assert c.put(f"/api/orcamentos/{o['id']}", headers=outra, json=corpo).status_code == 404
    visual = aceitar(c, c.post("/api/usuarios/convites", headers=h,
                               json={"nome": "Visual", "email": email_unico(), "papel": "visualizador"}).json()["token"])
    assert c.put(f"/api/orcamentos/{o['id']}", headers=visual, json=corpo).status_code == 403
    assert c.get(f"/api/orcamentos/{o['id']}", headers=h).json()["cliente"] == "Cliente"


def test_excluir_orcamento_cujo_projeto_esteve_numa_entrega_cancelada(c, nova_fabrica):
    # bug: o vínculo entrega↔projeto ficava para trás e o PostgreSQL recusava a exclusão (erro 500)
    from test_logistica import _entrega
    from test_projetos import _rapido

    _, h, _ = nova_fabrica(plano="fabrica")
    o = _rapido(c, h, [("Sala", 4, 5)])
    c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
    p = c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C1"]}).json()
    e = c.post("/api/entregas", headers=h, json=_entrega([p])).json()
    assert c.patch(f"/api/entregas/{e['id']}/status", headers=h, json={"status": "cancelada"}).status_code == 200
    assert c.patch(f"/api/projetos/{p['id']}/status", headers=h, json={"status": "cancelado"}).status_code == 200
    r = c.delete(f"/api/orcamentos/{o['id']}", headers=h)
    assert r.status_code == 200, r.text
    assert c.get(f"/api/orcamentos/{o['id']}", headers=h).status_code == 404
    assert c.get(f"/api/entregas/{e['id']}", headers=h).status_code == 200  # a entrega cancelada fica no histórico


def test_orcamento_sem_cliente_ou_com_total_negativo_e_recusado(c, nova_fabrica):
    # bug: dava para salvar orçamento com cliente vazio (pulando etapas na edição) e total negativo (desconto > 100%)
    from test_projetos import _rapido

    _, h, _ = nova_fabrica()
    assert c.post("/api/orcamentos", headers=h, json={"cliente": "   ", "dados": {}}).status_code == 422
    assert c.post("/api/orcamentos", headers=h, json={"cliente": "Fulano", "total": -10, "dados": {}}).status_code == 422
    o = _rapido(c, h, [("Sala", 4, 5)])
    r = c.put(f"/api/orcamentos/{o['id']}", headers=h, json={**{k: o[k] for k in ("obra", "cidade", "telefone", "dados")},
                                                           "cliente": "", "total": o["total"]})
    assert r.status_code == 422
