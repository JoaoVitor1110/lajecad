"""Plantas em DWG: convertidas para DXF pelo lajecad-dwg2dxf (acadrust) antes da leitura."""

import asyncio
from pathlib import Path

import ezdxf
import pytest

from app import dwg
from app.dxf_import import ErroDXF, importar_dxf
from app.routers import projeto

AMOSTRA = Path(__file__).parent / "fixtures" / "casa_exemplo.dwg"
sem_conversor = pytest.mark.skipif(not dwg.disponivel(), reason="lajecad-dwg2dxf não instalado (cargo install --path tools/dwg2dxf)")


@pytest.fixture
def dono(c, nova_fabrica):
    return nova_fabrica()[1]


def _enviar(c, h, nome, conteudo):
    return c.post("/api/projeto/importar", files={"arquivo": (nome, conteudo)}, headers=h)


@sem_conversor
def test_planta_em_dwg_e_lida(c, dono):
    r = _enviar(c, dono, "planta.dwg", AMOSTRA.read_bytes())
    assert r.status_code == 200, r.text
    # a mesma casa do DXF de exemplo, agora vinda de um DWG
    areas = {a["nome"]: a["area_m2"] for a in r.json()["ambientes"]}
    assert set(areas) == {"SALA", "BANHEIRO", "COZINHA", "QUARTO 1", "QUARTO 2"}
    assert areas["SALA"] == pytest.approx(4.85 * 5.85, abs=0.01)


@sem_conversor
def test_dwg_corrompido_pede_dxf(c, dono):
    r = _enviar(c, dono, "planta.dwg", b"AC1018" + b"\x00lixo" * 200)
    assert r.status_code == 422 and "Salvar como › DXF" in r.json()["detail"]


@sem_conversor
def test_arquivo_que_nao_e_dwg(c, dono):
    r = _enviar(c, dono, "planta.dwg", b"%PDF-1.7 isto e um pdf")
    assert r.status_code == 422 and "não parece ser um DWG" in r.json()["detail"]


def test_servidor_sem_conversor_pede_dxf(c, dono, monkeypatch):
    monkeypatch.setattr(dwg, "DWG2DXF", "conversor-que-nao-existe")
    r = _enviar(c, dono, "planta.dwg", b"AC1018")
    assert r.status_code == 415 and "Salvar como › DXF" in r.json()["detail"]


def test_formato_desconhecido(c, dono):
    assert _enviar(c, dono, "planta.pdf", b"x").status_code == 415


def test_importacao_roda_fora_do_laco_de_eventos(c, dono, monkeypatch):
    # bug: a leitura (segundos de CPU numa planta real) rodava dentro do laço de eventos e travava o servidor
    # inteiro, para todas as fábricas, enquanto durava
    def importar_falso(conteudo, unidade):
        with pytest.raises(RuntimeError):
            asyncio.get_running_loop()  # numa thread separada não há laço rodando
        return {"ok": True}

    monkeypatch.setattr(projeto, "importar_dxf", importar_falso)
    r = _enviar(c, dono, "planta.dxf", b"0\nEOF\n")
    assert r.status_code == 200 and r.json() == {"ok": True}


def test_dxf_com_handle_invalido_da_erro_claro(tmp_path):
    # bug: DXF com handle "0" (comum em arquivo convertido por outros programas) estourava ValueError e virava erro 500
    doc = ezdxf.new()
    linha = doc.modelspace().add_line((0, 0), (5, 0))
    caminho = tmp_path / "ruim.dxf"
    doc.saveas(caminho)
    texto = caminho.read_text().replace(f"\n  5\n{linha.dxf.handle}\n", "\n  5\n0\n", 1)
    with pytest.raises(ErroDXF):
        importar_dxf(texto.encode())
