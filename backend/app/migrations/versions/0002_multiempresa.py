"""Multiempresa: empresas, usuários, links de senha e empresa_id nos dados

Dados que já existiam (do MVP de uma fábrica só) passam para a empresa "Minha fábrica".

Revision ID: 0002
Revises: 0001
"""

from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TABELAS_DA_EMPRESA = ("sistemas_laje", "configuracao", "orcamentos")


def upgrade() -> None:
    op.create_table(
        "empresas",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("nome", sa.String(160), nullable=False),
        sa.Column("cnpj", sa.String(20), nullable=False),
        sa.Column("plano", sa.String(20), nullable=False),
        sa.Column("ativa", sa.Boolean, nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "usuarios",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("empresa_id", sa.Integer, sa.ForeignKey("empresas.id", name="fk_usuarios_empresa"), nullable=True),
        sa.Column("nome", sa.String(160), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("senha_hash", sa.String(255), nullable=True),
        sa.Column("papel", sa.String(20), nullable=False),
        sa.Column("superadmin", sa.Boolean, nullable=False),
        sa.Column("ativo", sa.Boolean, nullable=False),
        sa.Column("token_versao", sa.Integer, nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ultimo_acesso", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_usuarios_email", "usuarios", ["email"], unique=True)
    op.create_index("ix_usuarios_empresa_id", "usuarios", ["empresa_id"])
    op.create_table(
        "tokens_senha",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("usuario_id", sa.Integer,
                  sa.ForeignKey("usuarios.id", name="fk_tokens_usuario", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("expira_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("usado_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tokens_senha_usuario_id", "tokens_senha", ["usuario_id"])

    for tabela in TABELAS_DA_EMPRESA:
        with op.batch_alter_table(tabela) as t:
            t.add_column(sa.Column("empresa_id", sa.Integer, nullable=True))
    with op.batch_alter_table("orcamentos") as t:
        t.add_column(sa.Column("numero", sa.Integer, nullable=True))
        t.add_column(sa.Column("criado_por_id", sa.Integer, nullable=True))

    # dados do MVP: vão para uma empresa criada agora
    conexao = op.get_bind()
    existentes = sum(conexao.execute(sa.text(f"SELECT COUNT(*) FROM {t}")).scalar() for t in TABELAS_DA_EMPRESA)
    if existentes:
        conexao.execute(
            sa.text("INSERT INTO empresas (nome, cnpj, plano, ativa, criado_em) VALUES (:n, '', 'fabrica', :a, :c)"),
            {"n": "Minha fábrica", "a": True, "c": datetime.now(timezone.utc)},
        )
        empresa_id = conexao.execute(sa.text("SELECT MAX(id) FROM empresas")).scalar()
        for tabela in TABELAS_DA_EMPRESA:
            conexao.execute(sa.text(f"UPDATE {tabela} SET empresa_id = :e"), {"e": empresa_id})
        conexao.execute(sa.text("UPDATE orcamentos SET numero = id"))
        # se houver mais de uma configuração antiga, fica só a primeira
        conexao.execute(sa.text("DELETE FROM configuracao WHERE id <> (SELECT MIN(id) FROM configuracao)"))

    with op.batch_alter_table("sistemas_laje") as t:
        t.alter_column("empresa_id", existing_type=sa.Integer, nullable=False)
        t.create_foreign_key("fk_sistemas_empresa", "empresas", ["empresa_id"], ["id"])
        t.create_index("ix_sistemas_laje_empresa_id", ["empresa_id"])
    with op.batch_alter_table("configuracao") as t:
        t.alter_column("empresa_id", existing_type=sa.Integer, nullable=False)
        t.create_foreign_key("fk_configuracao_empresa", "empresas", ["empresa_id"], ["id"])
        t.create_unique_constraint("uq_configuracao_empresa_id", ["empresa_id"])
    with op.batch_alter_table("orcamentos") as t:
        t.alter_column("empresa_id", existing_type=sa.Integer, nullable=False)
        t.alter_column("numero", existing_type=sa.Integer, nullable=False)
        t.create_foreign_key("fk_orcamentos_empresa", "empresas", ["empresa_id"], ["id"])
        t.create_foreign_key("fk_orcamentos_usuario", "usuarios", ["criado_por_id"], ["id"], ondelete="SET NULL")
        t.create_index("ix_orcamentos_empresa_id", ["empresa_id"])
        t.create_unique_constraint("uq_orcamentos_empresa_numero", ["empresa_id", "numero"])


def downgrade() -> None:
    with op.batch_alter_table("orcamentos") as t:
        t.drop_constraint("uq_orcamentos_empresa_numero", type_="unique")
        t.drop_index("ix_orcamentos_empresa_id")
        t.drop_constraint("fk_orcamentos_usuario", type_="foreignkey")
        t.drop_constraint("fk_orcamentos_empresa", type_="foreignkey")
        t.drop_column("criado_por_id")
        t.drop_column("numero")
        t.drop_column("empresa_id")
    with op.batch_alter_table("configuracao") as t:
        t.drop_constraint("uq_configuracao_empresa_id", type_="unique")
        t.drop_constraint("fk_configuracao_empresa", type_="foreignkey")
        t.drop_column("empresa_id")
    with op.batch_alter_table("sistemas_laje") as t:
        t.drop_index("ix_sistemas_laje_empresa_id")
        t.drop_constraint("fk_sistemas_empresa", type_="foreignkey")
        t.drop_column("empresa_id")
    op.drop_table("tokens_senha")
    op.drop_table("usuarios")
    op.drop_table("empresas")
