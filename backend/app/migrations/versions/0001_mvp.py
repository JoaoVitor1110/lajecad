"""Tabelas do MVP (uma fábrica só)

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sistemas_laje",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("nome", sa.String(120), nullable=False),
        sa.Column("altura_cm", sa.Float, nullable=False),
        sa.Column("enchimento", sa.String(40), nullable=False),
        sa.Column("intereixo_m", sa.Float, nullable=False),
        sa.Column("comp_bloco_m", sa.Float, nullable=False),
        sa.Column("consumo_concreto_m3m2", sa.Float, nullable=False),
        sa.Column("vao_max_m", sa.Float, nullable=False),
        sa.Column("preco_vigota_m", sa.Float, nullable=False),
        sa.Column("preco_bloco_un", sa.Float, nullable=False),
        sa.Column("ativo", sa.Integer, nullable=False),
    )
    op.create_table(
        "configuracao",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("dados", sa.JSON, nullable=False),
    )
    op.create_table(
        "orcamentos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("cliente", sa.String(160), nullable=False),
        sa.Column("obra", sa.String(200), nullable=False),
        sa.Column("cidade", sa.String(120), nullable=False),
        sa.Column("telefone", sa.String(40), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("area_m2", sa.Float, nullable=False),
        sa.Column("total", sa.Float, nullable=False),
        sa.Column("dados", sa.JSON, nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("orcamentos")
    op.drop_table("configuracao")
    op.drop_table("sistemas_laje")
