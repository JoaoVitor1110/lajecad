"""Cadastro de clientes, criado a partir dos orçamentos existentes

Revision ID: 0006
Revises: 0005
"""

import re
import unicodedata
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def _chave(nome: str, telefone: str) -> tuple[str, str]:
    # mesma regra do app (app/clientes.py): nome sem diferença de maiúsculas/espaços + só os dígitos do telefone
    nome = unicodedata.normalize("NFKD", " ".join((nome or "").split())).encode("ascii", "ignore").decode()
    return nome.casefold(), re.sub(r"\D", "", telefone or "")


def upgrade() -> None:
    op.create_table(
        "clientes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("empresa_id", sa.Integer, sa.ForeignKey("empresas.id", name="fk_clientes_empresa"), nullable=False),
        sa.Column("nome", sa.String(160), nullable=False),
        sa.Column("telefone", sa.String(40), nullable=False, server_default=""),
        sa.Column("email", sa.String(160), nullable=False, server_default=""),
        sa.Column("cidade", sa.String(120), nullable=False, server_default=""),
        sa.Column("observacoes", sa.String(2000), nullable=False, server_default=""),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_clientes_empresa_nome", "clientes", ["empresa_id", "nome"])
    with op.batch_alter_table("orcamentos") as t:
        t.add_column(sa.Column("cliente_id", sa.Integer, nullable=True))
        t.create_foreign_key("fk_orcamentos_cliente", "clientes", ["cliente_id"], ["id"], ondelete="SET NULL")
        t.create_index("ix_orcamentos_cliente_id", ["cliente_id"])

    # um cliente por nome + telefone em cada fábrica, com os dados do orçamento mais recente
    con = op.get_bind()
    clientes = sa.Table("clientes", sa.MetaData(), sa.Column("id", sa.Integer, primary_key=True),
                        sa.Column("empresa_id", sa.Integer), sa.Column("nome", sa.String), sa.Column("telefone", sa.String),
                        sa.Column("cidade", sa.String),
                        sa.Column("criado_em"))  # sem tipo: repassa o valor lido como veio (texto no SQLite)
    linhas = con.execute(sa.text(
        "SELECT id, empresa_id, cliente, telefone, cidade, criado_em FROM orcamentos ORDER BY criado_em DESC, id DESC"
    )).all()
    criados: dict[tuple, int] = {}
    for oid, empresa_id, nome, telefone, cidade, criado_em in linhas:
        if not (nome or "").strip():
            continue
        chave = (empresa_id, *_chave(nome, telefone))
        if chave not in criados:
            r = con.execute(clientes.insert().values(
                empresa_id=empresa_id, nome=" ".join(nome.split()), telefone=telefone or "", cidade=cidade or "",
                criado_em=criado_em or datetime.now(timezone.utc)))
            criados[chave] = r.inserted_primary_key[0]
        con.execute(sa.text("UPDATE orcamentos SET cliente_id = :c WHERE id = :o"), {"c": criados[chave], "o": oid})


def downgrade() -> None:
    with op.batch_alter_table("orcamentos") as t:
        t.drop_index("ix_orcamentos_cliente_id")
        t.drop_constraint("fk_orcamentos_cliente", type_="foreignkey")
        t.drop_column("cliente_id")
    op.drop_index("ix_clientes_empresa_nome", "clientes")
    op.drop_table("clientes")
