import os
import tempfile

import ezdxf
import pytest

os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/teste.db"
os.environ["ADMIN_EMAIL"] = "teste@fabrica.com"
os.environ["ADMIN_PASSWORD"] = "segredo"

from fastapi.testclient import TestClient  # noqa: E402

from app.config import SAMPLES_DIR  # noqa: E402
from app.dxf_import import ErroDXF, importar_dxf  # noqa: E402
from app.main import app  # noqa: E402
from app.paginacao import paginar_painel  # noqa: E402
from app.seed import CONFIG_PADRAO, SISTEMAS_EXEMPLO  # noqa: E402

H12 = SISTEMAS_EXEMPLO[1]
CALC = CONFIG_PADRAO["calculo"]


def test_exemplo_encontra_os_cinco_ambientes_com_nomes():
    r = importar_dxf((SAMPLES_DIR / "casa_exemplo.dxf").read_bytes())
    nomes = {a["nome"]: a["area_m2"] for a in r["ambientes"]}
    assert set(nomes) == {"SALA", "BANHEIRO", "COZINHA", "QUARTO 1", "QUARTO 2"}
    assert nomes["SALA"] == pytest.approx(4.85 * 5.85, abs=0.01)
    assert r["avisos"] == []


def test_desenho_em_milimetros_e_convertido_para_metros(tmp_path):
    doc = ezdxf.new()
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (4000, 0), (4000, 3000), (0, 3000)], close=True)
    caminho = tmp_path / "mm.dxf"
    doc.saveas(caminho)
    r = importar_dxf(caminho.read_bytes())
    assert r["escala_m"] == 0.001
    assert r["ambientes"][0]["area_m2"] == pytest.approx(12.0)


def test_arquivo_invalido_gera_erro_claro():
    with pytest.raises(ErroDXF):
        importar_dxf(b"isto nao e um dxf")


def test_vigotas_seguem_o_menor_vao():
    r = paginar_painel([[0, 0], [5, 0], [5, 3], [0, 3]], H12, CALC)
    assert r["vao_maximo_m"] == pytest.approx(3.0)
    # 5 m / 0,42 m de intereixo -> 12 vigotas de 3,00 + 2×0,05 de apoio = 3,10 m
    assert r["quantitativos"]["vigotas_un"] == 12
    assert {v["comprimento_m"] for v in r["vigotas"]} == {3.1}
    assert r["avisos"] == []


def test_painel_em_l_gera_vigotas_de_comprimentos_diferentes():
    l = [[0, 0], [6, 0], [6, 2.5], [3, 2.5], [3, 4.5], [0, 4.5]]
    r = paginar_painel(l, H12, CALC, direcao="y")
    assert {v["comprimento_m"] for v in r["vigotas"]} == {4.6, 2.6}


def test_vao_acima_do_maximo_gera_aviso():
    r = paginar_painel([[0, 0], [8, 0], [8, 6], [0, 6]], H12, CALC)
    assert any("acima do máximo" in a for a in r["avisos"])
    assert any("nervura" in a for a in r["avisos"])


def test_fluxo_completo_pela_api():
    with TestClient(app) as c:
        assert c.get("/api/sistemas").status_code == 401
        assert c.post("/api/auth/login", json={"email": "x", "senha": "y"}).status_code == 401

        token = c.post("/api/auth/login", json={"email": "teste@fabrica.com", "senha": "segredo"}).json()["token"]
        h = {"Authorization": f"Bearer {token}"}

        sistemas = c.get("/api/sistemas", headers=h).json()
        assert len(sistemas) == 4

        planta = c.get("/api/projeto/exemplo", headers=h).json()
        paineis = [{**a, "sistema_id": sistemas[1]["id"]} for a in planta["ambientes"]]
        pag = c.post("/api/projeto/paginar", json={"paineis": paineis}, headers=h).json()
        assert len(pag["paineis"]) == 5
        assert sum(p["quantidade"] for p in pag["producao"]) == sum(
            p["resultado"]["quantitativos"]["vigotas_un"] for p in pag["paineis"])

        with open(SAMPLES_DIR / "casa_exemplo.dxf", "rb") as f:
            up = c.post("/api/projeto/importar", files={"arquivo": ("casa.dxf", f)}, headers=h)
        assert up.status_code == 200 and len(up.json()["ambientes"]) == 5
        dwg = c.post("/api/projeto/importar", files={"arquivo": ("casa.dwg", b"x")}, headers=h)
        assert dwg.status_code == 415

        o = c.post("/api/orcamentos", json={"cliente": "João", "total": 1000, "area_m2": 98}, headers=h).json()
        assert c.patch(f"/api/orcamentos/{o['id']}/status", json={"status": "aprovado"}, headers=h).json()["status"] == "aprovado"
        assert c.get("/api/orcamentos", headers=h).json()[0]["cliente"] == "João"
