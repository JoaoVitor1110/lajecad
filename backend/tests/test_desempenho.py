"""Listas e painel não podem carregar a planta (centenas de KB por orçamento e por projeto) só para mostrar resumos."""

import json
import re
from contextlib import contextmanager

import pytest
from sqlalchemy import event, text

from app.db import engine
from test_logistica import _entrega
from test_projetos import _rapido

# a coluna inteira aparece como "orcamentos.dados AS ..."; extrair só uma chave do JSON aparece de outro jeito
COLUNA_INTEIRA = re.compile(r"\b(orcamentos|projetos)\.(dados|planta) AS\b")


@contextmanager
def _sql():
    comandos: list[str] = []

    def guardar(_conn, _cursor, comando, *_):
        comandos.append(comando)

    event.listen(engine, "before_cursor_execute", guardar)
    try:
        yield comandos
    finally:
        event.remove(engine, "before_cursor_execute", guardar)


@pytest.fixture
def fabrica(c, nova_fabrica):
    _, h, _ = nova_fabrica(plano="fabrica")
    for _ in range(3):
        o = _rapido(c, h, [("Sala", 4, 5), ("Quarto", 3, 4)])
        c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
        p = c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C1"]}).json()
        c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C2"]})
        c.post("/api/entregas", headers=h, json=_entrega([p]))
    return h, o


@pytest.mark.parametrize("rota", ["/api/orcamentos", "/api/projetos", "/api/painel?dias=90", "/api/entregas",
                                  "/api/logistica/a-programar", "/api/clientes"])
def test_listas_nao_carregam_a_planta(c, fabrica, rota):
    # bug: com 100 orçamentos pela planta (DWG real), estas telas levavam 1,3 a 2,3 s para devolver ~25 KB, porque
    # liam a planta inteira de cada orçamento e de cada projeto (≈44 MB) e jogavam fora
    h, _ = fabrica
    with _sql() as comandos:
        r = c.get(rota, headers=h)
    assert r.status_code == 200, r.text
    pesados = [cmd for cmd in comandos if COLUNA_INTEIRA.search(cmd)]
    assert not pesados, f"{rota} carregou a coluna dados inteira:\n" + "\n".join(pesados)


def test_listas_continuam_com_cliente_e_obra(c, fabrica):
    h, o = fabrica
    projetos = c.get("/api/projetos", headers=h).json()
    assert projetos[0]["cliente"] == "Cliente" and projetos[0]["orcamento_numero"] == o["numero"]
    entregas = c.get("/api/entregas", headers=h).json()
    assert entregas[0]["cliente"] == "Cliente" and entregas[0]["obra"] == "Sobrado"
    fila = c.get("/api/logistica/a-programar", headers=h).json()
    assert fila and fila[0]["cliente"] == "Cliente" and fila[0]["peso_kg"] > 0
    painel = c.get("/api/painel?dias=90", headers=h).json()
    assert painel["producao"] and painel["logistica"]["proximas"][0]["cliente"] == "Cliente"


def test_planta_fica_fora_de_dados_e_volta_no_detalhe(c, nova_fabrica):
    # bug: mesmo extraindo só uma chave do JSON, o banco lia o documento inteiro (com a planta) de cada linha; a planta
    # agora fica em coluna própria e `dados` só tem o que as listas usam
    _, h, _ = nova_fabrica(plano="fabrica")
    planta = c.get("/api/projeto/exemplo", headers=h).json()
    sis = c.get("/api/sistemas", headers=h).json()[1]
    paineis = [{**{k: a[k] for k in ("id", "nome", "pontos")}, "sistema_id": sis["id"], "direcao": "auto"} for a in planta["ambientes"][:2]]
    pag = c.post("/api/projeto/paginar", headers=h, json={"paineis": paineis}).json()
    o = c.post("/api/orcamentos", headers=h, json={"cliente": "Planta", "total": 1, "dados": {
        "tipo": "planta", "planta": planta, "paginacao": pag, "sistemas": [sis]}}).json()
    assert o["dados"]["planta"] == planta
    with engine.connect() as con:
        dados, guardada = con.execute(text("SELECT dados, planta FROM orcamentos WHERE id = :i"), {"i": o["id"]}).one()
    dados = json.loads(dados) if isinstance(dados, str) else dados
    guardada = json.loads(guardada) if isinstance(guardada, str) else guardada
    assert "planta" not in dados and guardada == planta
    assert c.get(f"/api/orcamentos/{o['id']}", headers=h).json()["dados"]["planta"] == planta

    c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
    p = c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": [paineis[0]["id"]]}).json()
    assert c.get(f"/api/projetos/{p['id']}", headers=h).json()["dados"]["planta"] == planta  # a OF desenha a planta
    with engine.connect() as con:
        dados_p, planta_p = con.execute(text("SELECT dados, planta FROM projetos WHERE id = :i"), {"i": p["id"]}).one()
    # sem cópia da planta no projeto: dobrava o banco e os backups
    assert "planta" not in (json.loads(dados_p) if isinstance(dados_p, str) else dados_p) and planta_p is None


def test_lista_de_entregas_nao_faz_uma_consulta_por_entrega(c, nova_fabrica):
    # bug (revisão): a lista buscava os ajudantes de cada entrega numa consulta separada (N+1)
    from test_logistica import _entrega
    from test_projetos import _rapido

    _, h, _ = nova_fabrica(plano="fabrica")
    ajudantes = [c.post("/api/equipe", headers=h, json={"nome": f"Ajudante {i}", "funcao": "ajudante"}).json()["id"]
                 for i in range(2)]
    motorista = c.post("/api/equipe", headers=h, json={"nome": "Motorista", "funcao": "motorista"}).json()["id"]

    def contar():
        with _sql() as comandos:
            lista = c.get("/api/entregas", headers=h).json()
        return len(comandos), lista

    for n in range(6):
        o = _rapido(c, h, [("Sala", 4, 5)])
        c.patch(f"/api/orcamentos/{o['id']}/status", headers=h, json={"status": "aprovado"})
        p = c.post("/api/projetos", headers=h, json={"orcamento_id": o["id"], "paineis": ["C1"]}).json()
        r = c.post("/api/entregas", headers=h, json=_entrega([p], ajudantes=ajudantes, motorista_id=motorista))
        assert r.status_code == 200, r.text
        if n == 1:
            com_duas, _ = contar()
    com_seis, lista = contar()
    assert com_seis == com_duas, f"{com_duas} consultas com 2 entregas, {com_seis} com 6"
    assert lista[0]["ajudantes_nomes"] == ["Ajudante 0", "Ajudante 1"] and lista[0]["motorista"]["nome"] == "Motorista"
