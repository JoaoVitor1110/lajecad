from app.config import SAMPLES_DIR
from app.db import SessionLocal
from app.models import Usuario

from conftest import SENHA, aceitar, auth, email_unico, entrar


def convidar(c, dono, papel: str, email: str | None = None):
    email = email or email_unico(papel)
    r = c.post("/api/usuarios/convites", headers=dono, json={"nome": papel.title(), "email": email, "papel": papel})
    assert r.status_code == 200, r.text
    return r.json(), email


def test_admin_cria_fabrica_e_dono_aceita_o_convite(c, admin):
    email = email_unico("dono")
    r = c.post("/api/admin/empresas", headers=admin,
               json={"nome": "Lajes Horizonte", "cnpj": "12.345.678/0001-90", "plano": "profissional",
                     "dono_nome": "Carla", "dono_email": email.upper()})
    assert r.status_code == 200
    token = r.json()["token"]

    link = c.get(f"/api/auth/link/{token}").json()
    assert link == {"tipo": "convite", "nome": "Carla", "email": email, "empresa": "Lajes Horizonte"}

    # antes de aceitar o convite não dá para entrar
    assert c.post("/api/auth/login", json={"email": email, "senha": "qualquer"}).status_code == 401

    assert c.post("/api/auth/definir-senha", json={"token": token, "senha": "curta"}).status_code == 422
    h = aceitar(c, token)
    eu = c.get("/api/auth/eu", headers=h).json()
    assert eu["usuario"]["papel"] == "dono"
    assert eu["empresa"]["nome"] == "Lajes Horizonte"
    assert "usuarios.gerenciar" in eu["permissoes"]

    # link é de uso único
    assert c.post("/api/auth/definir-senha", json={"token": token, "senha": SENHA}).status_code == 404
    entrar(c, email)

    # a fábrica nova já vem com os sistemas e a configuração de exemplo, com o nome dela
    assert len(c.get("/api/sistemas", headers=h).json()) == 4
    cfg = c.get("/api/configuracao", headers=h).json()
    assert cfg["fabrica"]["nome"] == "Lajes Horizonte"
    assert cfg["fabrica"]["cnpj"] == "12.345.678/0001-90"


def test_senha_guardada_so_como_hash_argon2(c, nova_fabrica):
    _, _, email = nova_fabrica()
    with SessionLocal() as db:
        u = db.query(Usuario).filter(Usuario.email == email).one()
        assert u.senha_hash.startswith("$argon2id$")
        assert SENHA not in u.senha_hash


def test_uma_fabrica_nao_ve_dados_da_outra(c, nova_fabrica):
    _, a, _ = nova_fabrica("Fábrica A")
    _, b, _ = nova_fabrica("Fábrica B")

    oa = c.post("/api/orcamentos", headers=a, json={"cliente": "Cliente da A", "total": 100}).json()
    ob = c.post("/api/orcamentos", headers=b, json={"cliente": "Cliente da B", "total": 200}).json()
    assert oa["numero"] == 1 and ob["numero"] == 1  # numeração própria de cada fábrica

    assert [o["cliente"] for o in c.get("/api/orcamentos", headers=b).json()] == ["Cliente da B"]
    assert c.get(f"/api/orcamentos/{oa['id']}", headers=b).status_code == 404
    assert c.patch(f"/api/orcamentos/{oa['id']}/status", headers=b, json={"status": "perdido"}).status_code == 404
    assert c.delete(f"/api/orcamentos/{oa['id']}", headers=b).status_code == 404

    sistema_a = c.get("/api/sistemas", headers=a).json()[0]
    ids_b = {s["id"] for s in c.get("/api/sistemas", headers=b).json()}
    assert sistema_a["id"] not in ids_b
    assert c.put(f"/api/sistemas/{sistema_a['id']}", headers=b, json={**sistema_a, "preco_vigota_m": 1}).status_code == 404

    # B não consegue paginar usando um sistema da A
    painel = {"id": "P1", "nome": "Sala", "pontos": [[0, 0], [4, 0], [4, 3], [0, 3]], "sistema_id": sistema_a["id"]}
    assert c.post("/api/projeto/paginar", headers=b, json={"paineis": [painel]}).status_code == 422

    # configuração de uma não afeta a outra
    cfg_b = c.get("/api/configuracao", headers=b).json()
    cfg_b["precos"]["frete_km"] = 99
    c.put("/api/configuracao", headers=b, json=cfg_b)
    assert c.get("/api/configuracao", headers=a).json()["precos"]["frete_km"] != 99


def test_permissoes_por_papel(c, nova_fabrica):
    _, dono, _ = nova_fabrica(plano="fabrica")
    vendedor = aceitar(c, convidar(c, dono, "vendedor")[0]["token"])
    visualizador = aceitar(c, convidar(c, dono, "visualizador")[0]["token"])
    gerente = aceitar(c, convidar(c, dono, "gerente")[0]["token"])
    sistema = c.get("/api/sistemas", headers=dono).json()[0]
    cfg = c.get("/api/configuracao", headers=dono).json()

    # vendedor: orçamentos sim, preços e usuários não
    o = c.post("/api/orcamentos", headers=vendedor, json={"cliente": "Venda"})
    assert o.status_code == 200 and o.json()["autor"] == "Vendedor"
    assert c.put(f"/api/sistemas/{sistema['id']}", headers=vendedor, json=sistema).status_code == 403
    assert c.put("/api/configuracao", headers=vendedor, json=cfg).status_code == 403
    assert c.get("/api/usuarios", headers=vendedor).status_code == 403

    # visualizador: só leitura
    assert c.get("/api/orcamentos", headers=visualizador).status_code == 200
    assert c.post("/api/orcamentos", headers=visualizador, json={"cliente": "x"}).status_code == 403

    # gerente: preços e configurações, mas não usuários
    assert c.put(f"/api/sistemas/{sistema['id']}", headers=gerente, json=sistema).status_code == 200
    assert c.put("/api/configuracao", headers=gerente, json=cfg).status_code == 200
    assert c.post("/api/usuarios/convites", headers=gerente, json={"email": email_unico()}).status_code == 403


def test_limite_de_usuarios_do_plano(c, nova_fabrica):
    _, dono, _ = nova_fabrica(plano="basico")  # até 2 usuários ativos
    convite, _ = convidar(c, dono, "vendedor")
    r = c.post("/api/usuarios/convites", headers=dono, json={"email": email_unico(), "papel": "vendedor"})
    assert r.status_code == 409 and "até 2" in r.json()["detail"]

    c.patch(f"/api/usuarios/{convite['usuario']['id']}", headers=dono, json={"ativo": False})
    assert c.post("/api/usuarios/convites", headers=dono, json={"email": email_unico()}).status_code == 200
    lista = c.get("/api/usuarios", headers=dono).json()
    assert lista["limite"] == 2 and lista["ativos"] == 2


def test_fabrica_sempre_tem_um_dono_ativo(c, nova_fabrica):
    _, dono, _ = nova_fabrica(plano="fabrica")
    eu = c.get("/api/auth/eu", headers=dono).json()["usuario"]
    assert c.patch(f"/api/usuarios/{eu['id']}", headers=dono, json={"papel": "vendedor"}).status_code == 409
    assert c.patch(f"/api/usuarios/{eu['id']}", headers=dono, json={"ativo": False}).status_code == 409

    segundo = aceitar(c, convidar(c, dono, "dono")[0]["token"])
    assert c.patch(f"/api/usuarios/{eu['id']}", headers=segundo, json={"papel": "gerente"}).status_code == 200


def test_trocar_senha_encerra_as_outras_sessoes(c, nova_fabrica):
    _, dono, email = nova_fabrica()
    r = c.post("/api/auth/senha", headers=dono, json={"senha_atual": "errada", "nova": "outra-senha-forte"})
    assert r.status_code == 422
    r = c.post("/api/auth/senha", headers=dono, json={"senha_atual": SENHA, "nova": "outra-senha-forte"})
    assert r.status_code == 200
    assert c.get("/api/auth/eu", headers=dono).status_code == 401
    assert c.get("/api/auth/eu", headers=auth(r.json()["token"])).status_code == 200
    entrar(c, email, "outra-senha-forte")


def test_link_de_redefinicao_e_desativacao(c, nova_fabrica):
    _, dono, _ = nova_fabrica(plano="fabrica")
    convite, email = convidar(c, dono, "vendedor")
    vendedor = aceitar(c, convite["token"])
    uid = convite["usuario"]["id"]

    token = c.post(f"/api/usuarios/{uid}/link-senha", headers=dono).json()["token"]
    assert c.get(f"/api/auth/link/{token}").json()["tipo"] == "redefinicao"
    aceitar(c, token, "senha-nova-do-vendedor")
    assert c.get("/api/auth/eu", headers=vendedor).status_code == 401  # sessão antiga caiu
    vendedor = entrar(c, email, "senha-nova-do-vendedor")

    c.patch(f"/api/usuarios/{uid}", headers=dono, json={"ativo": False})
    assert c.get("/api/auth/eu", headers=vendedor).status_code == 401
    assert c.post("/api/auth/login", json={"email": email, "senha": "senha-nova-do-vendedor"}).status_code == 401


def test_fabrica_suspensa_perde_o_acesso(c, admin, nova_fabrica):
    empresa, dono, email = nova_fabrica()
    c.patch(f"/api/admin/empresas/{empresa['id']}", headers=admin, json={"ativa": False})
    r = c.get("/api/orcamentos", headers=dono)
    assert r.status_code == 401 and "suspenso" in r.json()["detail"]
    assert c.post("/api/auth/login", json={"email": email, "senha": SENHA}).status_code == 403
    c.patch(f"/api/admin/empresas/{empresa['id']}", headers=admin, json={"ativa": True})
    entrar(c, email)


def test_admin_acessa_fabrica_para_suporte(c, admin, nova_fabrica):
    empresa, dono, _ = nova_fabrica("Fábrica do Suporte")
    c.post("/api/orcamentos", headers=dono, json={"cliente": "Cliente X"})

    assert c.get("/api/orcamentos", headers=admin).status_code == 409  # precisa escolher a fábrica
    lista = c.get("/api/admin/empresas", headers=admin).json()
    linha = next(e for e in lista if e["id"] == empresa["id"])
    assert linha["orcamentos"] == 1 and linha["usuarios"] == 1

    r = c.post(f"/api/admin/empresas/{empresa['id']}/acessar", headers=admin).json()
    assert r["empresa"]["nome"] == "Fábrica do Suporte" and r["usuario"]["superadmin"]
    dentro = auth(r["token"])
    assert [o["cliente"] for o in c.get("/api/orcamentos", headers=dentro).json()] == ["Cliente X"]
    assert c.get("/api/usuarios", headers=dentro).status_code == 200

    fora = auth(c.post("/api/admin/sair-da-empresa", headers=dentro).json()["token"])
    assert c.get("/api/orcamentos", headers=fora).status_code == 409

    # dono de fábrica não entra na área do administrador
    assert c.get("/api/admin/empresas", headers=dono).status_code == 403


def test_bloqueio_depois_de_muitas_senhas_erradas(c, nova_fabrica):
    _, _, email = nova_fabrica()
    for _ in range(8):
        assert c.post("/api/auth/login", json={"email": email, "senha": "errada"}).status_code == 401
    r = c.post("/api/auth/login", json={"email": email, "senha": SENHA})
    assert r.status_code == 429


def test_cadastro_publico_cria_fabrica_no_plano_basico(c):
    email = email_unico("cadastro")
    dados = {"empresa": "Lajes do Vale", "nome": "Paulo", "email": email, "senha": SENHA}
    r = c.post("/api/auth/cadastro", json=dados)
    assert r.status_code == 200
    assert r.json()["empresa"]["plano"] == "basico" and r.json()["usuario"]["papel"] == "dono"
    assert c.post("/api/auth/cadastro", json=dados).status_code == 409
    assert c.get("/api/auth/publico").json()["permite_cadastro"] is True


def test_convite_com_email_ja_usado(c, nova_fabrica):
    _, dono_a, email_a = nova_fabrica(plano="fabrica")
    _, dono_b, _ = nova_fabrica(plano="fabrica")
    r = c.post("/api/usuarios/convites", headers=dono_b, json={"email": email_a})
    assert r.status_code == 409


def test_fluxo_de_orcamento_completo(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    sistemas = c.get("/api/sistemas", headers=h).json()
    planta = c.get("/api/projeto/exemplo", headers=h).json()
    paineis = [{**a, "sistema_id": sistemas[1]["id"]} for a in planta["ambientes"]]
    pag = c.post("/api/projeto/paginar", json={"paineis": paineis}, headers=h).json()
    assert len(pag["paineis"]) == 5
    assert sum(p["quantidade"] for p in pag["producao"]) == sum(
        p["resultado"]["quantitativos"]["vigotas_un"] for p in pag["paineis"])

    with open(SAMPLES_DIR / "casa_exemplo.dxf", "rb") as f:
        up = c.post("/api/projeto/importar", files={"arquivo": ("casa.dxf", f)}, headers=h)
    assert up.status_code == 200 and len(up.json()["ambientes"]) == 5
    assert c.post("/api/projeto/importar", files={"arquivo": ("casa.pdf", b"x")}, headers=h).status_code == 415

    o = c.post("/api/orcamentos", json={"cliente": "João", "total": 1000, "area_m2": 98}, headers=h).json()
    assert c.patch(f"/api/orcamentos/{o['id']}/status", json={"status": "aprovado"}, headers=h).json()["status"] == "aprovado"
    assert c.get("/api/orcamentos", headers=h).json()[0]["cliente"] == "João"
    assert c.get("/api/sistemas").status_code == 401
