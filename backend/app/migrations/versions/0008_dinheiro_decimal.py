"""Dinheiro em decimal exato: total do orçamento e preços dos sistemas

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

COLUNAS = [("orcamentos", "total", sa.Numeric(14, 2)), ("sistemas_laje", "preco_vigota_m", sa.Numeric(12, 4)),
           ("sistemas_laje", "preco_bloco_un", sa.Numeric(12, 4))]


def upgrade() -> None:
    for tabela, coluna, tipo in COLUNAS:
        with op.batch_alter_table(tabela) as t:
            # no PostgreSQL o ROUND do numeric já arredonda meio centavo para cima (longe do zero)
            t.alter_column(coluna, existing_type=sa.Float, type_=tipo,
                           postgresql_using=f"ROUND({coluna}::numeric, {tipo.scale})")


def downgrade() -> None:
    for tabela, coluna, tipo in COLUNAS:
        with op.batch_alter_table(tabela) as t:
            t.alter_column(coluna, existing_type=tipo, type_=sa.Float)
