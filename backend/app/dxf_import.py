"""Leitura do projeto arquitetônico em DXF.

Extrai as linhas da planta (para desenhar na tela) e encontra os ambientes fechados,
que são os candidatos a painel de laje.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

import ezdxf
from ezdxf import path as dxfpath
from ezdxf import recover
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

# $INSUNITS do DXF -> fator para metros
UNIDADES = {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0}

MAX_SEGMENTOS = 60_000
AREA_MIN_AMBIENTE_M2 = 1.5
# área/perímetro: faixas de parede (finas) ficam abaixo disso, ambientes ficam acima
ESBELTEZ_MIN = 0.25


class ErroDXF(ValueError):
    pass


@dataclass
class _Coleta:
    segmentos: list[tuple[tuple[float, float], tuple[float, float]]]
    fechados: list[list[tuple[float, float]]]
    textos: list[tuple[str, float, float]]


def _ler_documento(conteudo: bytes):
    try:
        doc, _auditor = recover.read(io.BytesIO(conteudo))
    except (ezdxf.DXFStructureError, OSError) as exc:
        raise ErroDXF("Arquivo DXF inválido ou corrompido.") from exc
    return doc


def _coletar(entidades, coleta: _Coleta, profundidade: int = 0) -> None:
    for e in entidades:
        tipo = e.dxftype()
        if len(coleta.segmentos) > MAX_SEGMENTOS:
            return
        if tipo == "INSERT" and profundidade < 3:
            try:
                _coletar(e.virtual_entities(), coleta, profundidade + 1)
            except Exception:  # bloco com geometria não suportada: ignora
                continue
        elif tipo == "LINE":
            s, t = e.dxf.start, e.dxf.end
            coleta.segmentos.append(((s.x, s.y), (t.x, t.y)))
        elif tipo in ("LWPOLYLINE", "POLYLINE"):
            if tipo == "POLYLINE" and not e.is_2d_polyline:
                continue
            pts = [(v.x, v.y) for v in dxfpath.make_path(e).flattening(0.01)]
            fechada = e.is_closed or (len(pts) > 3 and pts[0] == pts[-1])
            if fechada and len(pts) >= 3:
                if pts[0] != pts[-1]:
                    pts.append(pts[0])
                coleta.fechados.append(pts[:-1])
            for a, b in zip(pts, pts[1:]):
                coleta.segmentos.append((a, b))
        elif tipo in ("ARC", "CIRCLE", "ELLIPSE", "SPLINE"):
            try:
                pts = [(v.x, v.y) for v in e.flattening(0.02)]
            except Exception:
                continue
            for a, b in zip(pts, pts[1:]):
                coleta.segmentos.append((a, b))
        elif tipo == "TEXT":
            p = e.dxf.insert
            coleta.textos.append((e.dxf.text, p.x, p.y))
        elif tipo == "MTEXT":
            p = e.dxf.insert
            coleta.textos.append((e.plain_text().split("\n")[0], p.x, p.y))


def _fator_escala(doc, extensao: float, unidade: str | None) -> float:
    if unidade in ("mm", "cm", "m"):
        return {"mm": 0.001, "cm": 0.01, "m": 1.0}[unidade]
    insunits = doc.header.get("$INSUNITS", 0)
    # a unidade declarada só vale se der um tamanho plausível de obra (1 a 500 m);
    # muitos arquivos dizem "metros" mas foram desenhados em mm ou cm
    if insunits in UNIDADES and 1 <= extensao * UNIDADES[insunits] <= 500:
        return UNIDADES[insunits]
    # sem unidade confiável: deduz pelo tamanho do desenho (uma casa tem ~10–40 m)
    if extensao > 2_000:
        return 0.001
    if extensao > 200:
        return 0.01
    return 1.0


def importar_dxf(conteudo: bytes, unidade: str | None = None) -> dict:
    doc = _ler_documento(conteudo)
    coleta = _Coleta([], [], [])
    _coletar(doc.modelspace(), coleta)
    if not coleta.segmentos:
        raise ErroDXF("Não encontrei linhas no espaço do modelo deste DXF.")

    xs = [c for s in coleta.segmentos for c in (s[0][0], s[1][0])]
    ys = [c for s in coleta.segmentos for c in (s[0][1], s[1][1])]
    extensao = max(max(xs) - min(xs), max(ys) - min(ys))
    k = _fator_escala(doc, extensao, unidade)
    ox, oy = min(xs), min(ys)

    def m(p):
        return (round((p[0] - ox) * k, 4), round((p[1] - oy) * k, 4))

    segmentos = [(m(a), m(b)) for a, b in coleta.segmentos if a != b]
    textos = [(t, *m((x, y))) for t, x, y in coleta.textos if t.strip()]

    ambientes = _encontrar_ambientes(segmentos, [[m(p) for p in f] for f in coleta.fechados], textos)

    largura = max(max(a[0], b[0]) for a, b in segmentos)
    altura = max(max(a[1], b[1]) for a, b in segmentos)
    return {
        "escala_m": k,
        "limites": [0, 0, round(largura, 3), round(altura, 3)],
        "linhas": [[a, b] for a, b in segmentos],
        "textos": [{"texto": t, "x": x, "y": y} for t, x, y in textos],
        "ambientes": ambientes,
        "avisos": _avisos(ambientes, extensao * k),
    }


def _encontrar_ambientes(segmentos, fechados, textos) -> list[dict]:
    linhas = [LineString(s) for s in segmentos]
    rede = unary_union(linhas)  # quebra as linhas nos cruzamentos
    candidatos = list(polygonize(rede))
    candidatos += [Polygon(f) for f in fechados if len(f) >= 3]

    ambientes: list[Polygon] = []
    for p in candidatos:
        if not p.is_valid:
            p = p.buffer(0)
        if p.is_empty or p.geom_type != "Polygon" or p.area < AREA_MIN_AMBIENTE_M2:
            continue
        if p.area / p.length < ESBELTEZ_MIN:
            continue
        # ignora duplicatas (polilinha fechada que coincide com a face já encontrada)
        if any(abs(p.area - q.area) < 0.05 and p.centroid.distance(q.centroid) < 0.05 for q in ambientes):
            continue
        ambientes.append(p)

    # remove faces que só existem por conter outras (ex.: contorno externo da casa)
    finais = [p for p in ambientes
              if not any(q is not p and p.contains(q.representative_point()) and q.area < p.area * 0.9
                         for q in ambientes)]

    saida = []
    for i, p in enumerate(sorted(finais, key=lambda g: (-g.centroid.y, g.centroid.x)), start=1):
        nome = next((t for t, x, y in textos if p.contains(Point(x, y))), None)
        saida.append({
            "id": f"A{i}",
            "nome": nome or f"Ambiente {i}",
            "area_m2": round(p.area, 2),
            "pontos": [[round(x, 4), round(y, 4)] for x, y in p.exterior.coords[:-1]],
        })
    return saida


def _avisos(ambientes: list[dict], extensao_m: float) -> list[str]:
    avisos = []
    if not ambientes:
        avisos.append("Nenhum ambiente fechado encontrado. Verifique se as paredes se encontram "
                      "nos cantos ou desenhe polilinhas fechadas no contorno das lajes.")
    if extensao_m > 300 or extensao_m < 2:
        avisos.append(f"O desenho mede {extensao_m:.1f} m. Confira a unidade (mm, cm ou m).")
    return avisos
