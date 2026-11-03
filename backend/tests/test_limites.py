"""Entradas absurdas não podem travar o servidor (bug encontrado na revisão de código)."""

import io
import time

import ezdxf
import pytest

from app.dxf_import import MAX_SEGMENTOS, ErroDXF, importar_dxf


def _sistema(c, h):
    s = c.get("/api/sistemas", headers=h).json()[0]
    return s.pop("id"), s


def test_sistema_com_intereixo_ou_bloco_zero_e_recusado(c, nova_fabrica):
    # bug: intereixo 0 era salvo e depois o cálculo das vigotas ficava em laço infinito (bloco 0: divisão por zero)
    _, h, _ = nova_fabrica()
    sid, s = _sistema(c, h)
    for campo in ("intereixo_m", "comp_bloco_m", "altura_cm"):
        r = c.put(f"/api/sistemas/{sid}", headers=h, json={**s, campo: 0})
        assert r.status_code == 422, (campo, r.text)
    assert c.post("/api/sistemas", headers=h, json={**s, "intereixo_m": -1}).status_code == 422


def test_parametros_de_calculo_zerados_sao_recusados(c, nova_fabrica):
    # bug: arredondamento 0 dava divisão por zero (500) em todo orçamento da fábrica
    _, h, _ = nova_fabrica()
    cfg = c.get("/api/configuracao", headers=h).json()
    for campo in ("arredondamento_m", "esp_linhas_escora_m", "esp_escoras_m", "area_painel_tela_m2"):
        r = c.put("/api/configuracao", headers=h, json={**cfg, "calculo": {**cfg["calculo"], campo: 0}})
        assert r.status_code == 422, (campo, r.text)
    assert c.get("/api/configuracao", headers=h).json()["calculo"] == cfg["calculo"]


def test_painel_gigante_e_recusado_sem_gastar_cpu(c, nova_fabrica):
    # bug: um painel de 20 km levava 7 s de CPU (e 2.000 km, 12 min) e qualquer usuário logado podia mandar
    _, h, _ = nova_fabrica()
    sid, _ = _sistema(c, h)
    inicio = time.monotonic()
    r = c.post("/api/projeto/paginar", headers=h, json={"paineis": [
        {"id": "C1", "nome": "Enorme", "sistema_id": sid, "pontos": [[0, 0], [20000, 0], [20000, 5], [0, 5]]}]})
    assert r.status_code == 422 and time.monotonic() - inicio < 2
    muitos = [{"id": f"C{i}", "nome": "x", "sistema_id": sid, "pontos": [[0, 0], [1, 0], [1, 1]]} for i in range(1001)]
    assert c.post("/api/projeto/paginar", headers=h, json={"paineis": muitos}).status_code == 422
    pontos = [[i * 0.001, 0] for i in range(5001)] + [[0, 1]]
    assert c.post("/api/projeto/paginar", headers=h, json={"paineis": [
        {"id": "C1", "nome": "x", "sistema_id": sid, "pontos": pontos}]}).status_code == 422
    # um painel grande de verdade (galpão de 60 × 40 m) continua passando
    r = c.post("/api/projeto/paginar", headers=h, json={"paineis": [
        {"id": "C1", "nome": "Galpão", "sistema_id": sid, "pontos": [[0, 0], [60, 0], [60, 40], [0, 40]]}]})
    assert r.status_code == 200


def _dxf(*entidades) -> bytes:
    doc = ezdxf.new()
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (5, 0), (5, 4), (0, 4)], close=True)
    for tipo, args in entidades:
        getattr(msp, tipo)(*args)
    texto = io.StringIO()
    doc.write(texto)
    return texto.getvalue().encode()


def test_circulo_enorme_no_dxf_nao_explode_a_memoria(c):
    # bug: o limite de segmentos só era conferido entre entidades; um CIRCLE de raio 1e9 virava ~500 mil
    # segmentos (21 s e 1,2 GB de memória), e raio 1e13 derrubava o servidor
    inicio = time.monotonic()
    with pytest.raises(ErroDXF, match="complexo"):
        importar_dxf(_dxf(("add_circle", ((0, 0), 1e9))), "m")
    assert time.monotonic() - inicio < 3


def test_desenho_no_limite_ainda_importa():
    planta = importar_dxf(_dxf(("add_circle", ((2, 2), 1))), "m")
    assert len(planta["linhas"]) < MAX_SEGMENTOS and planta["ambientes"]


def test_trocar_o_ip_no_x_forwarded_for_nao_libera_mais_tentativas_de_senha(c, nova_fabrica):
    # bug: atrás do proxy (--forwarded-allow-ips='*') o IP vem do X-Forwarded-For, que o atacante escolhe;
    # o bloqueio era por e-mail+IP, então trocar o cabeçalho a cada 7 tentativas dava chutes ilimitados
    from fastapi.testclient import TestClient
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    from app.main import app

    _, _, email = nova_fabrica()
    atras_do_proxy = TestClient(ProxyHeadersMiddleware(app, trusted_hosts="*"))
    codigos = [atras_do_proxy.post("/api/auth/login", json={"email": email, "senha": "chute-errado"},
                                   headers={"X-Forwarded-For": f"10.0.{i // 250}.{i % 250}"}).status_code
               for i in range(40)]
    assert 429 in codigos
    # e a senha certa também espera o bloqueio passar (de outro IP qualquer)
    r = atras_do_proxy.post("/api/auth/login", json={"email": email, "senha": "senha-forte-123"},
                            headers={"X-Forwarded-For": "192.0.2.77"})
    assert r.status_code == 429
