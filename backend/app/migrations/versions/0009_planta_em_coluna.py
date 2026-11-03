"""Planta em coluna própria (fora de `dados`) em orçamentos e projetos

As listas e o painel liam `dados` inteiro (com a planta de centenas de KB) de cada orçamento e projeto, e até extrair
uma chave do JSON obrigava o banco a ler o documento todo. Com a planta à parte, `dados` fica pequeno.

Revision ID: 0009
Revises: 0008
"""

import json

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

LOTE = 50


def _ler(valor):
    return json.loads(valor) if isinstance(valor, str) else (valor or {})


def _mover(tabela: str, para_coluna: bool) -> None:
    con = op.get_bind()
    t = sa.Table(tabela, sa.MetaData(), sa.Column("id", sa.Integer, primary_key=True), sa.Column("dados", sa.JSON),
                 sa.Column("planta", sa.JSON))
    ultimo = 0
    while True:  # em lotes, para não trazer o banco inteiro para a memória
        ids = [r[0] for r in con.execute(sa.select(t.c.id).where(t.c.id > ultimo).order_by(t.c.id).limit(LOTE))]
        if not ids:
            return
        ultimo = ids[-1]
        for rid, dados, planta in con.execute(sa.select(t.c.id, t.c.dados, t.c.planta).where(t.c.id.in_(ids))):
            dados = _ler(dados)
            if para_coluna and "planta" in dados:
                planta = dados.pop("planta")
                con.execute(t.update().where(t.c.id == rid).values(dados=dados, planta=planta))
            elif not para_coluna and planta is not None:
                con.execute(t.update().where(t.c.id == rid).values(dados={**dados, "planta": _ler(planta)}, planta=None))


def upgrade() -> None:
    for tabela in ("orcamentos", "projetos"):
        with op.batch_alter_table(tabela) as t:
            t.add_column(sa.Column("planta", sa.JSON, nullable=True))
        _mover(tabela, para_coluna=True)
    # o projeto lê a planta do orçamento: a cópia só fica quando é diferente (orçamento editado depois de cancelar)
    con = op.get_bind()
    for pid, planta_p, planta_o in con.execute(sa.text(
            "SELECT p.id, p.planta, o.planta FROM projetos p JOIN orcamentos o ON o.id = p.orcamento_id"
            " WHERE p.planta IS NOT NULL")).all():
        if _ler(planta_p) == _ler(planta_o):
            con.execute(sa.text("UPDATE projetos SET planta = NULL WHERE id = :i"), {"i": pid})


def downgrade() -> None:
    # devolve a cada projeto a cópia da planta do orçamento, como era antes
    op.execute("UPDATE projetos SET planta = (SELECT o.planta FROM orcamentos o WHERE o.id = projetos.orcamento_id)"
               " WHERE planta IS NULL")
    for tabela in ("orcamentos", "projetos"):
        _mover(tabela, para_coluna=False)
        with op.batch_alter_table(tabela) as t:
            t.drop_column("planta")
