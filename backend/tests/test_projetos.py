import pytest

from app import auth
from conftest import aceitar, email_unico

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _rapido(c, h, comodos):
    """Orçamento rápido: cômodos vão × largura viram painéis retangulares paginados pela API."""
    sis = c.get("/api/sistemas", headers=h).json()[1]
    paineis = [{"id": f"C{i}", "nome": nome, "pontos": [[0, 0], [larg, 0], [larg, vao], [0, vao]],
                "sistema_id": sis["id"], "direcao": "y"} for i, (nome, vao, larg) in enumerate(comodos, start=1)]
    pag = c.post("/api/projeto/paginar", headers=h, json={"paineis": paineis}).json()
    area = sum(p["resultado"]["area_m2"] for p in pag["paineis"])
    dados = {"tipo": "rapido", "paginacao": pag, "sistemas": [sis],
             "comodos": [{"id": p["id"], "nome": p["nome"]} for p in paineis]}
    return c.post("/api/orcamentos", headers=h, json={"cliente": "Cliente", "obra": "Sobrado", "area_m2": area,
                                                      "total": 5000, "dados": dados}).json()


def test_orcamento_rapido_emite_projetos_por_partes_com_saldo(c, nova_fabrica):
    _, h, _ = nova_fabrica(plano="fabrica")
    o = _rapido(c, h, [("Térreo sala", 4, 5), ("Térreo cozinha", 3, 4), ("Superior", 3.5, 6)])

    r = c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C1", "C2"]})
    assert r.status_code == 409 and "Aprove" in r.json()["detail"]
    c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})

    p1 = c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C1", "C2"],
                                                  "observacoes": "Entregar térreo primeiro"}).json()
    assert p1["numero"] == 1 and p1["area_m2"] == 32 and p1["status"] == "emitido"
    assert p1["dados"]["tipo"] == "rapido" and len(p1["dados"]["comodos"]) == 2
    assert sum(l["quantidade"] for l in p1["dados"]["producao"]) == p1["dados"]["quantitativos"]["vigotas_un"]

    sit = c.get(f"/api/orcamentos/{o['id']}", headers=h).json()["situacao"]
    assert sit["area_emitida_m2"] == 32 and sit["saldo_m2"] == 21 and sit["ambientes_restantes"] == 1
    assert sit["paineis_emitidos"] == {"C1": 1, "C2": 1}

    # o mesmo ambiente não sai em dois projetos
    r = c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C2", "C3"]})
    assert r.status_code == 409 and "Térreo cozinha" in r.json()["detail"]

    p2 = c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C3"]}).json()
    assert p2["numero"] == 2
    assert c.get(f"/api/orcamentos/{o['id']}", headers=h).json()["situacao"]["saldo_m2"] == 0

    # orçamento com projeto ativo não muda nem é excluído
    assert c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "perdido"}).status_code == 409
    assert c.delete(f"/api/orcamentos/{o['id']}", headers=h).status_code == 409

    # produção: emitido -> em produção -> produzido; cancelar devolve o saldo
    assert c.patch(f"/api/projetos/{p1['id']}/status", headers=h, json={"status": "produzido"}).status_code == 409
    assert c.patch(f"/api/projetos/{p1['id']}/status", headers=h, json={"status": "em_producao"}).json()["status"] == "em_producao"
    assert c.patch(f"/api/projetos/{p1['id']}/status", headers=h, json={"status": "produzido"}).json()["status"] == "produzido"
    c.patch(f"/api/projetos/{p2['id']}/status", headers=h, json={"status": "cancelado"})
    assert c.patch(f"/api/projetos/{p2['id']}/status", headers=h, json={"status": "emitido"}).status_code == 409
    assert c.get(f"/api/orcamentos/{o['id']}", headers=h).json()["situacao"]["saldo_m2"] == 21

    lista = c.get("/api/projetos", headers=h).json()
    assert [p["numero"] for p in lista] == [2, 1] and lista[0]["cliente"] == "Cliente"
    assert [p["numero"] for p in c.get("/api/projetos?status=produzido", headers=h).json()] == [1]


def test_limite_de_projetos_do_plano(c, nova_fabrica, monkeypatch):
    monkeypatch.setitem(auth.LIMITE_PROJETOS_MES, "basico", 1)
    _, h, _ = nova_fabrica(plano="basico")
    o = _rapido(c, h, [("A", 3, 4), ("B", 3, 4)])
    c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
    assert c.get("/api/projetos/cota", headers=h).json() == {"plano": "basico", "limite": 1, "usados": 0, "restantes": 1}
    assert c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C1"]}).status_code == 200
    r = c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C2"]})
    assert r.status_code == 409 and "1 projetos por mês" in r.json()["detail"]
    assert c.get("/api/projetos/cota", headers=h).json()["restantes"] == 0


def test_projetos_respeitam_papel_e_fabrica(c, nova_fabrica):
    _, dono, _ = nova_fabrica(plano="fabrica")
    _, outra, _ = nova_fabrica(plano="fabrica")
    vendedor = aceitar(c, c.post("/api/usuarios/convites", headers=dono,
                                 json={"email": email_unico(), "papel": "vendedor"}).json()["token"])
    o = _rapido(c, dono, [("A", 3, 4)])
    c.patch(f"/api/orcamentos/{o['id']}/status", headers=dono, json={"status": "aprovado"})

    assert c.post("/api/projetos", headers=vendedor, json={"orcamento_id": o["id"], "paineis": ["C1"]}).status_code == 403
    assert c.post("/api/projetos", headers=outra, json={"orcamento_id": o["id"], "paineis": ["C1"]}).status_code == 404
    p = c.post("/api/projetos", headers=dono, json={"orcamento_id": o["id"], "paineis": ["C1"]}).json()
    assert c.get(f"/api/projetos/{p['id']}", headers=vendedor).status_code == 200  # vendedor consulta
    assert c.get(f"/api/projetos/{p['id']}", headers=outra).status_code == 404
    assert c.get("/api/projetos", headers=outra).json() == []
    assert c.post("/api/projetos", headers=dono, json={"orcamento_id": o["id"], "paineis": ["X9"]}).status_code == 422


def test_logo_da_fabrica_sai_na_configuracao_e_no_projeto(c, nova_fabrica):
    _, h, _ = nova_fabrica(plano="fabrica")
    assert c.post("/api/empresa/logo", headers=h, files={"arquivo": ("logo.svg", b"<svg/>")}).status_code == 415
    assert c.post("/api/empresa/logo", headers=h,
                  files={"arquivo": ("logo.png", PNG + b"\x00" * 600_000)}).status_code == 413
    url = c.post("/api/empresa/logo", headers=h, files={"arquivo": ("logo.png", PNG)}).json()["logo_url"]

    img = c.get(url)  # público: aparece na impressão sem precisar de login
    assert img.status_code == 200 and img.headers["content-type"] == "image/png" and img.content == PNG
    assert c.get(url[:-3] + "xxx").status_code == 404

    cfg = c.get("/api/configuracao", headers=h).json()
    assert cfg["logo_url"] == url
    c.put("/api/configuracao", headers=h, json=cfg)  # salvar com logo_url junto não grava o endereço na configuração
    assert c.get("/api/configuracao", headers=h).json()["logo_url"] == url

    o = _rapido(c, h, [("A", 3, 4)])
    c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
    p = c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C1"]}).json()
    assert p["dados"]["config"]["logo_url"] == url

    assert c.delete("/api/empresa/logo", headers=h).json() == {"logo_url": None}
    assert c.get(url).status_code == 404


@pytest.mark.parametrize("papel", ["vendedor", "visualizador"])
def test_so_dono_e_gerente_trocam_o_logo(c, nova_fabrica, papel):
    _, dono, _ = nova_fabrica(plano="fabrica")
    h = aceitar(c, c.post("/api/usuarios/convites", headers=dono, json={"email": email_unico(), "papel": papel}).json()["token"])
    assert c.post("/api/empresa/logo", headers=h, files={"arquivo": ("logo.png", PNG)}).status_code == 403
