"""Leitura de plantas reais: cada teste veio de um problema visto num projeto de arquiteto (DWG convertido)."""

import ezdxf
import pytest

from app.dxf_import import importar_dxf


def _dxf(tmp_path, desenhar, insunits=None) -> bytes:
    doc = ezdxf.new()
    if insunits is not None:
        doc.header["$INSUNITS"] = insunits
    desenhar(doc.modelspace())
    caminho = tmp_path / "planta.dxf"
    doc.saveas(caminho)
    return caminho.read_bytes()


def _retangulo(msp, x, y, largura, altura, **atributos):
    msp.add_lwpolyline([(x, y), (x + largura, y), (x + largura, y + altura), (x, y + altura)], close=True,
                       dxfattribs=atributos)


def _casa(msp):
    """Sala 5×4 e quarto 3×4 lado a lado, em metros, com os nomes no meio."""
    _retangulo(msp, 0, 0, 5, 4, layer="PAREDE")
    _retangulo(msp, 5, 0, 3, 4, layer="PAREDE")
    msp.add_text("Sala", dxfattribs={"insert": (2, 2), "layer": "TXT_1"})
    msp.add_text("Quarto", dxfattribs={"insert": (6, 2), "layer": "TXT_1"})


def test_cabecalho_em_polegadas_com_desenho_em_metros(tmp_path):
    # bug: o modelo do arquiteto dizia polegadas ($INSUNITS=1), o desenho estava em metros e a planta virava 0,2 m
    def desenhar(msp):
        _casa(msp)
        _retangulo(msp, 100, 0, 12, 30, layer="PLANTAS")  # planta de situação ao lado, como na folha real

    r = importar_dxf(_dxf(tmp_path, desenhar, insunits=1))
    assert r["escala_m"] == 1.0
    r["ambientes"] = [a for a in r["ambientes"] if a["nome"] in ("Sala", "Quarto")]
    assert {a["nome"]: a["area_m2"] for a in r["ambientes"]} == {"Sala": 20.0, "Quarto": 12.0}


def test_movel_dentro_do_ambiente_nao_some_com_o_ambiente(tmp_path):
    # bug: um ambiente com cama, vaso ou pia desenhados dentro era descartado como se fosse o contorno da casa
    def desenhar(msp):
        _casa(msp)
        _retangulo(msp, 5.5, 1.5, 1.6, 2.0, layer="0")  # cama do quarto, numa camada qualquer
        _retangulo(msp, 0.5, 0.5, 2.0, 0.9, layer="0")  # sofá da sala

    areas = {a["nome"]: a["area_m2"] for a in importar_dxf(_dxf(tmp_path, desenhar))["ambientes"]}
    # a laje cobre o ambiente inteiro: o móvel não abre um buraco na área
    assert areas["Sala"] == 20.0 and areas["Quarto"] == 12.0


def test_contorno_externo_da_casa_continua_fora(tmp_path):
    def desenhar(msp):
        _casa(msp)
        _retangulo(msp, -0.15, -0.15, 8.3, 4.3, layer="PAREDE")  # face externa da parede

    r = importar_dxf(_dxf(tmp_path, desenhar))
    assert sorted(a["area_m2"] for a in r["ambientes"]) == [12.0, 20.0]


def test_camadas_de_movel_telha_cota_e_carimbo_nao_viram_ambiente(tmp_path):
    # bug: telhas da planta de cobertura, móveis e o carimbo da folha apareciam como dezenas de "ambientes"
    def desenhar(msp):
        _casa(msp)
        for i in range(6):
            _retangulo(msp, 20 + i * 2, 0, 1.9, 3, layer="TELHAS")
        _retangulo(msp, 40, 0, 4, 3, layer="CARIMBO")
        _retangulo(msp, 0.5, 0.5, 2.5, 2, layer="MÓVEIS")
        msp.add_text("Planta de cobertura", dxfattribs={"insert": (21, 1), "layer": "TXT_0"})

    r = importar_dxf(_dxf(tmp_path, desenhar))
    assert sorted(a["nome"] for a in r["ambientes"]) == ["Quarto", "Sala"]
    # os textos continuam aparecendo na planta, mesmo em camada de texto
    assert any(t["texto"] == "Planta de cobertura" for t in r["textos"])


def test_movel_em_bloco_numa_camada_ignorada(tmp_path):
    def desenhar(msp):
        _casa(msp)
        bloco = msp.doc.blocks.new("CAMA")
        _retangulo(bloco, 0, 0, 1.6, 2.0)
        msp.add_blockref("CAMA", (5.5, 1.5), dxfattribs={"layer": "MÓVEIS"})

    r = importar_dxf(_dxf(tmp_path, desenhar))
    assert sorted(a["nome"] for a in r["ambientes"]) == ["Quarto", "Sala"]


@pytest.mark.parametrize("rotulo", ["A=20.00m2", "20,00 m²", "Área: 20,00m²", "I=25%", "7"])
def test_rotulo_de_area_nao_vira_nome_do_ambiente(tmp_path, rotulo):
    # bug: o primeiro texto dentro do ambiente era o rótulo "A=18.53m2", que virava o nome
    def desenhar(msp):
        _retangulo(msp, 0, 0, 5, 4, layer="PAREDE")
        msp.add_text(rotulo, dxfattribs={"insert": (2, 2.5), "layer": "TXT_1"})
        msp.add_text("Sala", dxfattribs={"insert": (2, 2), "layer": "TXT_1"})

    assert importar_dxf(_dxf(tmp_path, desenhar))["ambientes"][0]["nome"] == "Sala"


def test_ambientes_com_nome_vem_primeiro(tmp_path):
    def desenhar(msp):
        _retangulo(msp, 0, 10, 4, 4, layer="PLANTAS")  # face sem nome (ex.: um corte), mais acima na folha
        _casa(msp)

    ambientes = importar_dxf(_dxf(tmp_path, desenhar))["ambientes"]
    assert [a["nome"] for a in ambientes[:2]] == ["Sala", "Quarto"] and ambientes[2]["nome"].startswith("Ambiente")
    assert [a["com_nome"] for a in ambientes] == [True, True, False]
