"""Leitura do projeto arquitetônico em DXF.

Extrai as linhas da planta (para desenhar na tela) e encontra os ambientes fechados,
que são os candidatos a painel de laje.
"""

from __future__ import annotations

import io
import itertools
import re
import unicodedata
from dataclasses import dataclass

from ezdxf import path as dxfpath
from ezdxf import recover
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize, unary_union

# $INSUNITS do DXF -> fator para metros. Polegada e pé ficam de fora de propósito: no Brasil e em Portugal
# aparecem só como resto de modelo (desenho em metros com cabeçalho dizendo polegadas)
UNIDADES = {4: 0.001, 5: 0.01, 6: 1.0}

# camadas cuja geometria nunca é parede nem contorno de laje (os textos delas continuam valendo)
CAMADAS_IGNORADAS = ("cota", "dim", "txt", "text", "mobil", "movel", "moveis", "telha", "hach", "piso",
                     "carimbo", "selo", "folha", "vegeta", "arvore")

MAX_SEGMENTOS = 60_000
DESENHO_COMPLEXO = ("Desenho complexo demais para importar (muitas linhas ou curvas enormes). "
                    "Exporte só a planta baixa do pavimento, sem detalhes, cotas e hachuras.")
AREA_MIN_AMBIENTE_M2 = 1.5
# acima disso a face é moldura de folha, prancha ou terreno, não um ambiente que recebe laje
AREA_MAX_AMBIENTE_M2 = 300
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
    except Exception as exc:  # o ezdxf solta ValueError e outros em arquivo malformado (ex.: handle 0)
        raise ErroDXF("Arquivo DXF inválido ou corrompido.") from exc
    return doc


def _camada_ignorada(nome: str) -> bool:
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return any(chave in sem_acento for chave in CAMADAS_IGNORADAS)


def _e_rotulo(texto: str) -> bool:
    """Rótulo técnico (área, inclinação, cota) e não nome de ambiente: "A=18.53m2", "20,00 m²", "I=25%"."""
    t = texto.strip().lower()
    return bool(re.search(r"\d\s*m(2|²)", t) or re.match(r"^[a-z]{1,3}\s*=", t) or t.endswith("%")
                or re.fullmatch(r"[\d.,\s-]+", t))


def _pontos(gerador, coleta: _Coleta) -> list:
    """Pontos de uma curva sem passar do limite: um círculo de raio enorme vira milhões de pontos."""
    resto = MAX_SEGMENTOS - len(coleta.segmentos) + 1
    pts = list(itertools.islice(gerador, resto + 1))
    if len(pts) > resto:
        raise ErroDXF(DESENHO_COMPLEXO)
    return pts


def _coletar(entidades, coleta: _Coleta, profundidade: int = 0, so_textos: bool = False) -> None:
    for e in entidades:
        tipo = e.dxftype()
        if len(coleta.segmentos) > MAX_SEGMENTOS:
            raise ErroDXF(DESENHO_COMPLEXO)
        ignorar = so_textos or _camada_ignorada(e.dxf.get("layer", "0"))
        if ignorar and tipo not in ("TEXT", "MTEXT", "INSERT"):
            continue
        if tipo == "INSERT" and profundidade < 3:
            try:
                _coletar(e.virtual_entities(), coleta, profundidade + 1, so_textos=ignorar)
            except ErroDXF:
                raise
            except Exception:  # bloco com geometria não suportada: ignora
                continue
        elif tipo == "LINE":
            s, t = e.dxf.start, e.dxf.end
            coleta.segmentos.append(((s.x, s.y), (t.x, t.y)))
        elif tipo in ("LWPOLYLINE", "POLYLINE"):
            if tipo == "POLYLINE" and not e.is_2d_polyline:
                continue
            pts = [(v.x, v.y) for v in _pontos(dxfpath.make_path(e).flattening(0.01), coleta)]
            fechada = e.is_closed or (len(pts) > 3 and pts[0] == pts[-1])
            if fechada and len(pts) >= 3:
                if pts[0] != pts[-1]:
                    pts.append(pts[0])
                coleta.fechados.append(pts[:-1])
            for a, b in zip(pts, pts[1:]):
                coleta.segmentos.append((a, b))
        elif tipo in ("ARC", "CIRCLE", "ELLIPSE", "SPLINE"):
            try:
                pts = [(v.x, v.y) for v in _pontos(e.flattening(0.02), coleta)]
            except ErroDXF:
                raise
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
    # a unidade declarada só vale se for métrica e der um tamanho plausível de obra (1 a 500 m);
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
        if p.is_empty or p.geom_type != "Polygon":
            continue
        # a laje cobre o ambiente inteiro: móvel ou louça desenhado dentro não abre buraco na área
        p = Polygon(p.exterior)
        if p.area < AREA_MIN_AMBIENTE_M2:
            continue
        if p.area / p.length < ESBELTEZ_MIN:
            continue
        # ignora duplicatas (polilinha fechada que coincide com a face já encontrada)
        if any(abs(p.area - q.area) < 0.05 and p.centroid.distance(q.centroid) < 0.05 for q in ambientes):
            continue
        ambientes.append(p)

    pontos = [q.representative_point() for q in ambientes]

    def dentro(i: int, indices) -> list[int]:
        p = ambientes[i]
        return [j for j in indices if j != i and ambientes[j].area < p.area * 0.9 and p.contains(pontos[j])]

    todos = range(len(ambientes))
    # tira as faces que são só o contorno de outras (ex.: a casa toda): as de dentro cobrem quase tudo.
    # um ambiente com cama ou pia dentro fica, porque os móveis cobrem pouco da área
    contornos = set()
    for i in todos:
        filhos = dentro(i, todos)
        if filhos and unary_union([ambientes[j] for j in filhos]).area >= 0.6 * ambientes[i].area:
            contornos.add(i)
    restantes = [i for i in todos if i not in contornos]
    # o que sobrou dentro de um ambiente é móvel, louça ou pilar, não outra laje
    internos = {j for i in restantes if ambientes[i].area <= AREA_MAX_AMBIENTE_M2 for j in dentro(i, restantes)}
    finais = [ambientes[i] for i in restantes if i not in internos and ambientes[i].area <= AREA_MAX_AMBIENTE_M2]

    def nome_de(p):
        return next((t.strip() for t, x, y in textos if not _e_rotulo(t) and p.contains(Point(x, y))), None)

    # os ambientes com nome vêm primeiro na lista: numa folha com cortes e fachadas, as faces sem nome são o resto
    nomeados = [(nome_de(p), p) for p in finais]
    nomeados.sort(key=lambda np: (np[0] is None, -np[1].centroid.y, np[1].centroid.x))
    saida = []
    for i, (nome, p) in enumerate(nomeados, start=1):
        saida.append({
            "id": f"A{i}",
            "nome": nome or f"Ambiente {i}",
            "com_nome": nome is not None,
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
