"""Assinatura das fábricas (Asaas): situação, fim do teste e ids no Asaas

As fábricas que já existiam ficam isentas: a cobrança passa a valer só para quem o administrador escolher e para as
fábricas novas (que começam no teste grátis).

Revision ID: 0010
Revises: 0009
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("empresas") as t:
        t.add_column(sa.Column("assinatura", sa.String(20), nullable=False, server_default="isenta"))
        t.add_column(sa.Column("teste_ate", sa.Date, nullable=True))
        t.add_column(sa.Column("atraso_desde", sa.Date, nullable=True))
        t.add_column(sa.Column("acesso_ate", sa.Date, nullable=True))
        t.add_column(sa.Column("asaas_cliente", sa.String(40), nullable=True))
        t.add_column(sa.Column("asaas_assinatura", sa.String(40), nullable=True))
        t.create_index("ix_empresas_asaas_assinatura", ["asaas_assinatura"])
    with op.batch_alter_table("empresas") as t:
        t.alter_column("assinatura", server_default=None)  # daqui para frente o app decide (fábrica nova = teste)


def downgrade() -> None:
    with op.batch_alter_table("empresas") as t:
        t.drop_index("ix_empresas_asaas_assinatura")
        for coluna in ("asaas_assinatura", "asaas_cliente", "acesso_ate", "atraso_desde", "teste_ate", "assinatura"):
            t.drop_column(coluna)
