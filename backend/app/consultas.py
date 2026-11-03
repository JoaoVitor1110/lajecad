"""Consultas leves: projetos sem a planta.

Orçamento e projeto guardam a planta inteira em `dados` (centenas de KB num desenho real). Listas e painel só precisam
de algumas chaves; buscar a coluna inteira deixava cada tela segundos mais lenta a cada centena de projetos.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Callable

from sqlalchemy.orm import Query, Session

from .models import Empresa, Projeto


def projetos_leves(db: Session, *filtros, chaves: tuple[str, ...] = ("orcamento",),
                   ajustar: Callable[[Query], Query] | None = None, ordem=Projeto.numero) -> list[SimpleNamespace]:
    """Projetos com as colunas comuns e só `chaves` de dentro de `dados` (extraídas pelo próprio banco).

    Devolve objetos simples, só para leitura: não são do ORM, então nunca gravam um `dados` pela metade.
    """
    colunas = [c for c in Projeto.__table__.c if c.name not in ("dados", "planta")]
    partes = [Projeto.dados[k].label(f"_dados_{k}") for k in chaves]
    consulta = db.query(*colunas, *partes).filter(*filtros)
    if ajustar:
        consulta = ajustar(consulta)
    if ordem is not None:
        consulta = consulta.order_by(ordem)
    saida = []
    for linha in consulta:
        valores = linha._asdict()
        dados = {k: valores.pop(f"_dados_{k}") for k in chaves}
        saida.append(SimpleNamespace(**valores, dados={k: v for k, v in dados.items() if v is not None}))
    return saida


def separar_planta(dados: dict) -> tuple[dict, dict | None]:
    """Tira a planta de `dados` para gravar na coluna própria."""
    dados = dict(dados or {})
    return dados, dados.pop("planta", None)


def com_planta(obj) -> dict:
    """`dados` com a planta de volta, para a tela do orçamento (que a desenha)."""
    return {**(obj.dados or {}), "planta": obj.planta}


def travar_empresa(db: Session, empresa_id: int) -> None:
    """Fila por fábrica para o que confere e depois grava (emitir OF, programar entrega): o segundo pedido espera
    o primeiro terminar e já vê o que ele gravou. Sem isso, dois cliques juntos passavam os dois pela conferência
    ("já emitido?", "já está em outra entrega?", cota do plano). No SQLite (só testes) não faz nada."""
    db.query(Empresa.id).filter(Empresa.id == empresa_id).with_for_update().one()
