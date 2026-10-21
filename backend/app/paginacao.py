"""Paginação de laje treliçada unidirecional.

Para cada painel (contorno do vão livre), distribui as vigotas no sentido do menor vão,
com o intereixo do sistema escolhido, e calcula os quantitativos.
"""

from __future__ import annotations

import math
from collections import Counter

from shapely import affinity
from shapely.geometry import LineString, Polygon


def _arredondar_acima(valor: float, passo: float) -> float:
    return round(math.ceil(round(valor / passo, 6)) * passo, 3)


def _angulo_menor_vao(poly: Polygon) -> float:
    """Ângulo (graus) da direção do menor vão, usando o retângulo mínimo que envolve o painel."""
    caixa = list(poly.minimum_rotated_rectangle.exterior.coords)
    lados = [(caixa[i], caixa[i + 1]) for i in range(2)]
    a, b = min(lados, key=lambda l: math.dist(*l))
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def _segmentos(geom) -> list[LineString]:
    if geom.is_empty:
        return []
    if geom.geom_type == "LineString":
        return [geom]
    if hasattr(geom, "geoms"):
        return [g for g in geom.geoms if g.geom_type == "LineString"]
    return []


def paginar_painel(pontos: list[list[float]], sistema: dict, calculo: dict, direcao: str = "auto") -> dict:
    poly = Polygon(pontos)
    if not poly.is_valid:
        poly = poly.buffer(0)

    if direcao == "x":
        angulo = 0.0
    elif direcao == "y":
        angulo = 90.0
    else:
        angulo = _angulo_menor_vao(poly)

    # gira o painel para que as vigotas fiquem na vertical (eixo Y)
    origem = poly.centroid
    giro = 90.0 - angulo
    p = affinity.rotate(poly, giro, origin=origem)
    minx, miny, maxx, maxy = p.bounds

    intereixo = sistema["intereixo_m"]
    apoio = calculo["apoio_m"]
    passo = calculo["arredondamento_m"]

    vigotas = []
    x = minx + intereixo / 2
    while x < maxx - 0.05:
        corte = LineString([(x, miny - 1), (x, maxy + 1)])
        for seg in _segmentos(p.intersection(corte)):
            vao = seg.length
            if vao < 0.30:
                continue
            comprimento = _arredondar_acima(vao + 2 * apoio, passo)
            (x1, y1), (x2, y2) = seg.coords[0], seg.coords[-1]
            real = affinity.rotate(LineString([(x1, y1 - apoio), (x2, y2 + apoio)]), -giro, origin=origem)
            vigotas.append({
                "vao_m": round(vao, 3),
                "comprimento_m": comprimento,
                "p1": [round(c, 4) for c in real.coords[0]],
                "p2": [round(c, 4) for c in real.coords[-1]],
            })
        x += intereixo

    area = poly.area
    vao_maximo = max((v["vao_m"] for v in vigotas), default=0.0)
    largura = maxx - minx

    blocos = sum(math.ceil(v["vao_m"] / sistema["comp_bloco_m"]) for v in vigotas)
    linhas_escora = max(1, math.ceil(vao_maximo / calculo["esp_linhas_escora_m"]) - 1) if vigotas else 0
    escoras = linhas_escora * (math.ceil(largura / calculo["esp_escoras_m"]) + 1) if vigotas else 0
    paineis_tela = math.ceil(area * (1 + calculo["transpasse_tela"]) / calculo["area_painel_tela_m2"])

    avisos = []
    if vao_maximo > sistema["vao_max_m"]:
        avisos.append(f"Vão de {vao_maximo:.2f} m acima do máximo do sistema ({sistema['vao_max_m']:.2f} m). "
                      "Escolha uma laje mais alta ou crie um apoio intermediário.")
    if vao_maximo > calculo["vao_nervura_m"]:
        avisos.append(f"Vão acima de {calculo['vao_nervura_m']:.1f} m: prever nervura de travamento.")

    return {
        "angulo_graus": round(angulo, 2),
        "area_m2": round(area, 3),
        "vao_maximo_m": round(vao_maximo, 3),
        "vigotas": vigotas,
        "quantitativos": {
            "vigotas_un": len(vigotas),
            "vigotas_ml": round(sum(v["comprimento_m"] for v in vigotas), 2),
            "blocos_un": blocos,
            "concreto_m3": round(area * sistema["consumo_concreto_m3m2"], 3),
            "tela_paineis": paineis_tela,
            "escoras_un": escoras,
        },
        "avisos": avisos,
    }


def resumo_vigotas(paineis: list[dict]) -> list[dict]:
    """Tabela de produção: quantidade de vigotas por sistema e comprimento."""
    contagem: Counter = Counter()
    for painel in paineis:
        for v in painel["resultado"]["vigotas"]:
            contagem[(painel["sistema_id"], v["comprimento_m"])] += 1
    return [{"sistema_id": s, "comprimento_m": c, "quantidade": q}
            for (s, c), q in sorted(contagem.items(), key=lambda kv: (kv[0][0], -kv[0][1]))]
