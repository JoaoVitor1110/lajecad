"""Itens adicionais do orçamento (lajota, ferragem, viga, montagem...): catálogo por fábrica nas configurações."""

from conftest import aceitar, email_unico


def test_catalogo_de_exemplo_vem_nas_configuracoes(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    adicionais = c.get("/api/configuracao", headers=h).json()["adicionais"]
    viga = next(a for a in adicionais if a["id"] == "viga")
    assert viga["pergunta"] == "Vai ter viga de sustentação?" and viga["calculo"] == "manual"
    assert next(a for a in adicionais if a["id"] == "montagem")["calculo"] == "por_m2"


def test_fabrica_edita_o_proprio_catalogo(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    _, outra, _ = nova_fabrica("Outra")
    cfg = c.get("/api/configuracao", headers=h).json()
    cfg["adicionais"] = [{"id": "impermeabilizacao", "nome": "Impermeabilização", "unidade": "m²", "preco": 0.1 + 0.2,
                          "pergunta": "Vai impermeabilizar?", "calculo": "por_m2", "fator": 1.05}]
    r = c.put("/api/configuracao", headers=h, json=cfg)
    assert r.status_code == 200, r.text
    salvo = c.get("/api/configuracao", headers=h).json()["adicionais"]
    assert salvo == [{"id": "impermeabilizacao", "nome": "Impermeabilização", "unidade": "m²", "preco": 0.3,
                      "pergunta": "Vai impermeabilizar?", "calculo": "por_m2", "fator": 1.05, "ativo": True}]
    # a outra fábrica continua com o catálogo de exemplo
    assert any(a["id"] == "viga" for a in c.get("/api/configuracao", headers=outra).json()["adicionais"])
    # lista vazia também vale (a fábrica pode não querer nenhum)
    cfg["adicionais"] = []
    c.put("/api/configuracao", headers=h, json=cfg)
    assert c.get("/api/configuracao", headers=h).json()["adicionais"] == []


def test_item_adicional_invalido_e_recusado(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    cfg = c.get("/api/configuracao", headers=h).json()
    for ruim in ({"id": "x", "nome": "Preço negativo", "preco": -1}, {"id": "x", "nome": "", "preco": 1},
                 {"id": "x", "nome": "Cálculo errado", "preco": 1, "calculo": "por_kg"}, "não é item"):
        assert c.put("/api/configuracao", headers=h, json={**cfg, "adicionais": [ruim]}).status_code == 422


def test_vendedor_nao_altera_o_catalogo(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    vendedor = aceitar(c, c.post("/api/usuarios/convites", headers=h,
                                 json={"nome": "V", "email": email_unico(), "papel": "vendedor"}).json()["token"])
    cfg = c.get("/api/configuracao", headers=vendedor).json()
    assert c.put("/api/configuracao", headers=vendedor, json={**cfg, "adicionais": []}).status_code == 403
