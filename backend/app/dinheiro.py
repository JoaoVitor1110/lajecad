"""Arredondamento de dinheiro como no caixa: meio centavo sobe (longe do zero), sem o erro do ponto flutuante."""

from decimal import ROUND_HALF_UP, Decimal


def arredondar(valor: float | None, casas: int = 2) -> float:
    if valor is None:
        return 0.0
    # str() dá a forma decimal mais curta (1.005 -> "1.005"), então o Decimal não herda o ruído do float
    return float(Decimal(str(valor)).quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP))
