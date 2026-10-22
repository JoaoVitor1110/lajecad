"""Logo da fábrica e projetos (ordens de fabricação)

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("empresas") as t:
        t.add_column(sa.Column("logo", sa.LargeBinary, nullable=True))
        t.add_column(sa.Column("logo_tipo", sa.String(40), nullable=True))
        t.add_column(sa.Column("logo_hash", sa.String(64), nullable=True))

    op.create_table(
        "projetos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("empresa_id", sa.Integer, sa.ForeignKey("empresas.id", name="fk_projetos_empresa"), nullable=False),
        sa.Column("numero", sa.Integer, nullable=False),
        sa.Column("orcamento_id", sa.Integer,
                  sa.ForeignKey("orcamentos.id", name="fk_projetos_orcamento", ondelete="CASCADE"), nullable=False),
        sa.Column("criado_por_id", sa.Integer,
                  sa.ForeignKey("usuarios.id", name="fk_projetos_usuario", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("area_m2", sa.Float, nullable=False),
        sa.Column("paineis", sa.JSON, nullable=False),
        sa.Column("dados", sa.JSON, nullable=False),
        sa.Column("observacoes", sa.String(2000), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status_em", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("empresa_id", "numero", name="uq_projetos_empresa_numero"),
    )
    op.create_index("ix_projetos_empresa_id", "projetos", ["empresa_id"])
    op.create_index("ix_projetos_orcamento_id", "projetos", ["orcamento_id"])
    op.create_index("ix_projetos_empresa_status", "projetos", ["empresa_id", "status"])


def downgrade() -> None:
    op.drop_table("projetos")
    with op.batch_alter_table("empresas") as t:
        t.drop_column("logo_hash")
        t.drop_column("logo_tipo")
        t.drop_column("logo")
