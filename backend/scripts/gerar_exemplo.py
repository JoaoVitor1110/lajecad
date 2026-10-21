"""Gera app/samples/casa_exemplo.dxf: planta simples de casa térrea (12 × 9 m, paredes de 15 cm)."""

from pathlib import Path

import ezdxf

T = 0.15
DESTINO = Path(__file__).resolve().parent.parent / "app" / "samples" / "casa_exemplo.dxf"

# paredes internas: (x1, y1, x2, y2) do eixo inferior/esquerdo; a segunda linha fica a 15 cm
VERTICAIS = [(5.00, T, 9 - T), (8.50, 4.35, 9 - T)]
HORIZONTAIS = [(4.20, 5.15, 12 - T), (6.00, T, 5.00)]
AMBIENTES = [("SALA", 2.6, 3.0), ("BANHEIRO", 2.6, 7.5), ("COZINHA", 8.5, 2.2),
             ("QUARTO 1", 6.8, 6.6), ("QUARTO 2", 10.2, 6.6)]


def main() -> None:
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 6
    doc.layers.add("PAREDE", color=7)
    doc.layers.add("TEXTO", color=2)
    msp = doc.modelspace()

    def ret(x1, y1, x2, y2):
        for a, b in [((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))]:
            msp.add_line(a, b, dxfattribs={"layer": "PAREDE"})

    ret(0, 0, 12, 9)
    ret(T, T, 12 - T, 9 - T)
    for x, y1, y2 in VERTICAIS:
        for dx in (0, T):
            msp.add_line((x + dx, y1), (x + dx, y2), dxfattribs={"layer": "PAREDE"})
    for y, x1, x2 in HORIZONTAIS:
        for dy in (0, T):
            msp.add_line((x1, y + dy), (x2, y + dy), dxfattribs={"layer": "PAREDE"})
    for nome, x, y in AMBIENTES:
        msp.add_text(nome, height=0.25, dxfattribs={"layer": "TEXTO"}).set_placement((x, y))

    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(DESTINO)
    print(f"Gerado {DESTINO}")


if __name__ == "__main__":
    main()
