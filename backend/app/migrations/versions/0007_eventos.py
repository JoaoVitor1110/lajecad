"""Histórico de alterações (eventos)

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "eventos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("empresa_id", sa.Integer, sa.ForeignKey("empresas.id", name="fk_eventos_empresa"), nullable=False),
        sa.Column("usuario_id", sa.Integer, sa.ForeignKey("usuarios.id", name="fk_eventos_usuario", ondelete="SET NULL"),
                  nullable=True),
        sa.Column("usuario_nome", sa.String(160), nullable=False, server_default=""),
        sa.Column("entidade", sa.String(20), nullable=False),
        sa.Column("entidade_id", sa.Integer, nullable=True),
        sa.Column("acao", sa.String(40), nullable=False),
        sa.Column("resumo", sa.String(300), nullable=False),
        sa.Column("detalhes", sa.JSON, nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_eventos_empresa_entidade", "eventos", ["empresa_id", "entidade", "entidade_id"])
    op.create_index("ix_eventos_empresa_criado", "eventos", ["empresa_id", "criado_em"])


def downgrade() -> None:
    op.drop_index("ix_eventos_empresa_criado", "eventos")
    op.drop_index("ix_eventos_empresa_entidade", "eventos")
    op.drop_table("eventos")
