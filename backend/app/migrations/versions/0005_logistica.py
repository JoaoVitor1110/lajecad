"""Logística: veículos, equipe de entrega, entregas e peso dos sistemas

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("sistemas_laje") as t:
        t.add_column(sa.Column("peso_vigota_kg_m", sa.Float, nullable=False, server_default="10.5"))
        t.add_column(sa.Column("peso_bloco_kg", sa.Float, nullable=False, server_default="0.35"))
    # valores de exemplo por altura e enchimento; cada fábrica ajusta em Sistemas & preços
    op.execute("UPDATE sistemas_laje SET peso_vigota_kg_m = 9.5 WHERE altura_cm <= 13")
    op.execute("UPDATE sistemas_laje SET peso_vigota_kg_m = 11.5 WHERE altura_cm >= 19")
    op.execute("UPDATE sistemas_laje SET peso_bloco_kg = 1.9 WHERE enchimento <> 'EPS'")

    op.create_table(
        "veiculos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("empresa_id", sa.Integer, sa.ForeignKey("empresas.id", name="fk_veiculos_empresa"), nullable=False),
        sa.Column("nome", sa.String(120), nullable=False),
        sa.Column("placa", sa.String(10), nullable=False),
        sa.Column("tipo", sa.String(40), nullable=False),
        sa.Column("capacidade_kg", sa.Float, nullable=False),
        sa.Column("ativo", sa.Boolean, nullable=False),
    )
    op.create_index("ix_veiculos_empresa_id", "veiculos", ["empresa_id"])
    op.create_table(
        "equipe_entrega",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("empresa_id", sa.Integer, sa.ForeignKey("empresas.id", name="fk_equipe_empresa"), nullable=False),
        sa.Column("nome", sa.String(120), nullable=False),
        sa.Column("funcao", sa.String(20), nullable=False),
        sa.Column("telefone", sa.String(40), nullable=False),
        sa.Column("ativo", sa.Boolean, nullable=False),
    )
    op.create_index("ix_equipe_entrega_empresa_id", "equipe_entrega", ["empresa_id"])
    op.create_table(
        "entregas",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("empresa_id", sa.Integer, sa.ForeignKey("empresas.id", name="fk_entregas_empresa"), nullable=False),
        sa.Column("numero", sa.Integer, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("data", sa.Date, nullable=False),
        sa.Column("periodo", sa.String(20), nullable=False),
        sa.Column("veiculo_id", sa.Integer, sa.ForeignKey("veiculos.id", name="fk_entregas_veiculo"), nullable=True),
        sa.Column("motorista_id", sa.Integer, sa.ForeignKey("equipe_entrega.id", name="fk_entregas_motorista"),
                  nullable=True),
        sa.Column("ajudantes", sa.JSON, nullable=False),
        sa.Column("endereco", sa.JSON, nullable=False),
        sa.Column("contato_nome", sa.String(160), nullable=False),
        sa.Column("contato_telefone", sa.String(40), nullable=False),
        sa.Column("levar", sa.JSON, nullable=False),
        sa.Column("itens", sa.JSON, nullable=False),
        sa.Column("peso_kg", sa.Float, nullable=False),
        sa.Column("area_m2", sa.Float, nullable=False),
        sa.Column("observacoes", sa.String(2000), nullable=False),
        sa.Column("recebido_por", sa.String(160), nullable=False),
        sa.Column("criado_por_id", sa.Integer,
                  sa.ForeignKey("usuarios.id", name="fk_entregas_usuario", ondelete="SET NULL"), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("entregue_em", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("empresa_id", "numero", name="uq_entregas_empresa_numero"),
    )
    op.create_index("ix_entregas_empresa_id", "entregas", ["empresa_id"])
    op.create_index("ix_entregas_empresa_data", "entregas", ["empresa_id", "data"])
    op.create_table(
        "entregas_projetos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("entrega_id", sa.Integer,
                  sa.ForeignKey("entregas.id", name="fk_entregas_projetos_entrega", ondelete="CASCADE"), nullable=False),
        sa.Column("projeto_id", sa.Integer, sa.ForeignKey("projetos.id", name="fk_entregas_projetos_projeto"),
                  nullable=False),
    )
    op.create_index("ix_entregas_projetos_entrega_id", "entregas_projetos", ["entrega_id"])
    op.create_index("ix_entregas_projetos_projeto_id", "entregas_projetos", ["projeto_id"])


def downgrade() -> None:
    op.drop_table("entregas_projetos")
    op.drop_table("entregas")
    op.drop_table("equipe_entrega")
    op.drop_table("veiculos")
    with op.batch_alter_table("sistemas_laje") as t:
        t.drop_column("peso_bloco_kg")
        t.drop_column("peso_vigota_kg_m")
