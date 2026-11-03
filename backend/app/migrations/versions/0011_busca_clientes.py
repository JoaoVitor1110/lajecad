"""Clientes com nome, cidade e telefone normalizados, para buscar no banco

A busca de clientes e a ligação do orçamento ao cliente liam todos os clientes da fábrica para comparar em Python
(sem acento e sem maiúsculas). Com as colunas normalizadas e um índice, o banco filtra.

Revision ID: 0011
Revises: 0010
"""

import re
import unicodedata

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

LOTE = 500


def _busca(texto) -> str:  # cópia de models.texto_busca: a migração não muda se o app mudar
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return " ".join(sem_acento.split()).casefold()


def upgrade() -> None:
    with op.batch_alter_table("clientes") as t:
        t.add_column(sa.Column("nome_busca", sa.String(160), nullable=False, server_default=""))
        t.add_column(sa.Column("cidade_busca", sa.String(120), nullable=False, server_default=""))
        t.add_column(sa.Column("telefone_digitos", sa.String(40), nullable=False, server_default=""))
    con = op.get_bind()
    c = sa.Table("clientes", sa.MetaData(), sa.Column("id", sa.Integer, primary_key=True), sa.Column("nome", sa.String),
                 sa.Column("cidade", sa.String), sa.Column("telefone", sa.String), sa.Column("nome_busca", sa.String),
                 sa.Column("cidade_busca", sa.String), sa.Column("telefone_digitos", sa.String))
    ultimo = 0
    while True:
        linhas = con.execute(sa.select(c.c.id, c.c.nome, c.c.cidade, c.c.telefone).where(c.c.id > ultimo)
                             .order_by(c.c.id).limit(LOTE)).all()
        if not linhas:
            break
        ultimo = linhas[-1][0]
        for rid, nome, cidade, telefone in linhas:
            con.execute(c.update().where(c.c.id == rid).values(
                nome_busca=_busca(nome), cidade_busca=_busca(cidade), telefone_digitos=re.sub(r"\D", "", telefone or "")))
    with op.batch_alter_table("clientes") as t:
        for coluna in ("nome_busca", "cidade_busca", "telefone_digitos"):
            t.alter_column(coluna, server_default=None)
        t.create_index("ix_clientes_empresa_nome_busca", ["empresa_id", "nome_busca"])


def downgrade() -> None:
    with op.batch_alter_table("clientes") as t:
        t.drop_index("ix_clientes_empresa_nome_busca")
        for coluna in ("telefone_digitos", "cidade_busca", "nome_busca"):
            t.drop_column(coluna)
