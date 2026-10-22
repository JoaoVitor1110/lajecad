import pytest

from conftest import aceitar, email_unico
from test_projetos import _rapido


def _fabrica_com_projetos(c, nova_fabrica, comodos=(("Sala", 4, 5), ("Quarto", 3, 4))):
    _, h, _ = nova_fabrica(plano="fabrica")
    o = _rapido(c, h, list(comodos))
    c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
    projetos = [c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": [f"C{i}"]}).json()
                for i in range(1, len(comodos) + 1)]
    return h, o, projetos


def _entrega(projetos, **extra):
    return {"projetos": [p["id"] for p in projetos], "data": "2026-11-03", "periodo": "manha",
            "endereco": {"logradouro": "Rua das Aroeiras", "numero": "171", "cidade": "Ribeirão Preto - SP"},
            "contato_nome": "Marcos", "contato_telefone": "(16) 99812-4410", **extra}


def test_peso_da_carga_vem_dos_projetos_e_dos_pesos_do_sistema(c, nova_fabrica):
    h, _, (p1, _) = _fabrica_com_projetos(c, nova_fabrica)
    sis = next(s for s in c.get("/api/sistemas", headers=h).json() if s["id"] == p1["dados"]["sistemas"][0]["id"])
    c.put(f"/api/sistemas/{sis['id']}", headers=h, json={**sis, "peso_vigota_kg_m": 10, "peso_bloco_kg": 0.5})
    cfg = c.get("/api/configuracao", headers=h).json()
    assert cfg["calculo"]["peso_tela_painel_kg"] == 6.0  # campo novo aparece com o valor padrão

    q = p1["dados"]["quantitativos"]
    r = c.post("/api/entregas/previa", headers=h, json={"projetos": [p1["id"]]}).json()
    esperado = q["vigotas_ml"] * 10 + q["blocos_un"] * 0.5 + q["tela_paineis"] * 6 + q["escoras_un"] * 12
    assert r["peso_kg"] == pytest.approx(esperado, abs=0.5)
    assert {i["categoria"] for i in r["itens"]} == {"vigotas", "blocos", "tela", "escoras"}

    so_vigotas = c.post("/api/entregas/previa", headers=h, json={
        "projetos": [p1["id"]], "levar": {"blocos": False, "tela": False, "escoras": False}}).json()
    assert so_vigotas["peso_kg"] == pytest.approx(q["vigotas_ml"] * 10, abs=0.5)


def test_entrega_tira_o_projeto_da_fila_e_marca_entregue_na_baixa(c, nova_fabrica):
    h, o, (p1, p2) = _fabrica_com_projetos(c, nova_fabrica)
    fila = c.get("/api/logistica/a-programar", headers=h).json()
    assert {p["numero"] for p in fila} == {1, 2} and fila[0]["peso_kg"] > 0

    e = c.post("/api/entregas", headers=h, json=_entrega([p1, p2])).json()
    assert e["numero"] == 1 and e["status"] == "programada" and e["peso_kg"] > 0
    assert e["cliente"] == "Cliente" and len(e["projetos"]) == 2
    assert c.get("/api/logistica/a-programar", headers=h).json() == []

    # o mesmo projeto não vai em duas entregas, e não se cancela projeto com entrega
    r = c.post("/api/entregas", headers=h, json=_entrega([p1]))
    assert r.status_code == 409 and "E-0001" in r.json()["detail"]
    r = c.patch(f"/api/projetos/{p1['id']}/status", headers=h, json={"status": "cancelado"})
    assert r.status_code == 409

    assert c.get(f"/api/projetos/{p1['id']}", headers=h).json()["entrega"]["numero"] == 1

    c.patch(f"/api/entregas/{e['id']}/status", headers=h, json={"status": "em_rota"})
    r = c.patch(f"/api/entregas/{e['id']}/status", headers=h, json={"status": "entregue", "recebido_por": "Sr. Marcos"}).json()
    assert r["status"] == "entregue" and r["recebido_por"] == "Sr. Marcos" and r["entregue_em"]
    assert {p["status"] for p in r["projetos"]} == {"entregue"}
    assert c.patch(f"/api/projetos/{p1['id']}/status", headers=h, json={"status": "em_producao"}).status_code == 409
    # entregue continua contando como emitido no saldo do orçamento
    assert c.get(f"/api/orcamentos/{o['id']}", headers=h).json()["situacao"]["saldo_m2"] == 0

    # desfazer a baixa volta os projetos para produzido
    r = c.patch(f"/api/entregas/{e['id']}/status", headers=h, json={"status": "em_rota"}).json()
    assert {p["status"] for p in r["projetos"]} == {"produzido"} and r["recebido_por"] == ""

    # cancelar a entrega devolve os projetos para a fila
    c.patch(f"/api/entregas/{e['id']}/status", headers=h, json={"status": "cancelada"})
    assert len(c.get("/api/logistica/a-programar", headers=h).json()) == 2
    assert c.patch(f"/api/entregas/{e['id']}/status", headers=h, json={"status": "programada"}).status_code == 409


def test_avisos_de_capacidade_e_de_veiculo_ja_escalado(c, nova_fabrica):
    h, _, (p1, p2) = _fabrica_com_projetos(c, nova_fabrica)
    vuc = c.post("/api/veiculos", headers=h, json={"nome": "VW 11.180 (VUC)", "placa": "rpm2f30", "tipo": "VUC",
                                                   "capacidade_kg": 300}).json()
    assert vuc["placa"] == "RPM2F30"
    mot = c.post("/api/equipe", headers=h, json={"nome": "Fernando", "funcao": "motorista"}).json()
    aju = c.post("/api/equipe", headers=h, json={"nome": "Erivaldo", "funcao": "ajudante"}).json()

    e1 = c.post("/api/entregas", headers=h, json=_entrega([p1], veiculo_id=vuc["id"], motorista_id=mot["id"],
                                                         ajudantes=[aju["id"]])).json()
    assert any("capacidade" in a for a in e1["avisos"])
    assert e1["veiculo"]["nome"] == "VW 11.180 (VUC)" and e1["ajudantes_nomes"] == ["Erivaldo"]

    previa = c.post("/api/entregas/previa", headers=h, json={
        "projetos": [p2["id"]], "data": "2026-11-03", "periodo": "manha",
        "veiculo_id": vuc["id"], "motorista_id": mot["id"]}).json()
    assert any("veículo já está na entrega E-0001" in a for a in previa["avisos"])
    assert any("motorista já está" in a for a in previa["avisos"])
    outro_periodo = c.post("/api/entregas/previa", headers=h, json={
        "projetos": [p2["id"]], "data": "2026-11-03", "periodo": "tarde", "veiculo_id": vuc["id"]}).json()
    assert not any("já está" in a for a in outro_periodo["avisos"])

    # veículo desativado não entra em entrega nova
    c.put(f"/api/veiculos/{vuc['id']}", headers=h, json={**vuc, "ativo": False})
    assert c.post("/api/entregas", headers=h, json=_entrega([p2], veiculo_id=vuc["id"])).status_code == 409


def test_editar_so_entrega_programada(c, nova_fabrica):
    h, _, (p1, p2) = _fabrica_com_projetos(c, nova_fabrica)
    e = c.post("/api/entregas", headers=h, json=_entrega([p1])).json()
    r = c.put(f"/api/entregas/{e['id']}", headers=h, json=_entrega([p1, p2], periodo="tarde")).json()
    assert r["periodo"] == "tarde" and len(r["projetos"]) == 2 and r["peso_kg"] > e["peso_kg"]
    c.patch(f"/api/entregas/{e['id']}/status", headers=h, json={"status": "em_rota"})
    assert c.put(f"/api/entregas/{e['id']}", headers=h, json=_entrega([p1])).status_code == 409


def test_logistica_respeita_papel_e_fabrica(c, nova_fabrica):
    h, _, (p1, _) = _fabrica_com_projetos(c, nova_fabrica)
    _, outra, _ = nova_fabrica(plano="fabrica")
    vendedor = aceitar(c, c.post("/api/usuarios/convites", headers=h,
                                 json={"email": email_unico(), "papel": "vendedor"}).json()["token"])
    assert c.post("/api/entregas", headers=vendedor, json=_entrega([p1])).status_code == 403
    assert c.post("/api/veiculos", headers=vendedor, json={"nome": "Carro"}).status_code == 403
    assert c.post("/api/entregas", headers=outra, json=_entrega([p1])).status_code == 404

    e = c.post("/api/entregas", headers=h, json=_entrega([p1])).json()
    assert c.get(f"/api/entregas/{e['id']}", headers=vendedor).status_code == 200  # consulta
    assert c.get(f"/api/entregas/{e['id']}", headers=outra).status_code == 404
    assert c.get("/api/entregas", headers=outra).json() == []
    assert c.get("/api/logistica/a-programar", headers=outra).json() == []

    v = c.post("/api/veiculos", headers=h, json={"nome": "Munck"}).json()
    assert c.put(f"/api/veiculos/{v['id']}", headers=outra, json={"nome": "x"}).status_code == 404

    painel = c.get("/api/painel?dias=30", headers=h).json()["logistica"]
    assert painel["a_programar"] == 1 and painel["proximas"][0]["numero"] == e["numero"]
