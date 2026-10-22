"""Resumo do orçamento e data da última mudança de status (para o painel)

Revision ID: 0003
Revises: 0002
"""

import json
from collections import defaultdict

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def _resumir(dados: dict) -> dict:
    # cópia congelada de app/resumo.py na data desta migração
    paginacao = (dados or {}).get("paginacao") or {}
    paineis = paginacao.get("paineis") or []
    nomes = {s.get("id"): s.get("nome", f"Sistema {s.get('id')}") for s in (dados or {}).get("sistemas") or []}
    sistemas = defaultdict(lambda: {"area_m2": 0.0, "vigotas_ml": 0.0, "vigotas_un": 0})
    avisos, vao_max = [], 0.0
    for p in paineis:
        r = p.get("resultado") or {}
        q = r.get("quantitativos") or {}
        s = sistemas[p.get("sistema_id")]
        s["area_m2"] += r.get("area_m2", 0) or 0
        s["vigotas_ml"] += q.get("vigotas_ml", 0) or 0
        s["vigotas_un"] += q.get("vigotas_un", 0) or 0
        vao_max = max(vao_max, r.get("vao_maximo_m", 0) or 0)
        avisos += [f"{p.get('nome', 'Ambiente')}: {a}" for a in r.get("avisos") or []]
    return {
        "ambientes": len(paineis),
        "vao_max_m": round(vao_max, 3),
        "avisos": avisos,
        "sistemas": [{"id": sid, "nome": nomes.get(sid, f"Sistema {sid}"), "area_m2": round(v["area_m2"], 2),
                      "vigotas_ml": round(v["vigotas_ml"], 2), "vigotas_un": v["vigotas_un"]}
                     for sid, v in sistemas.items()],
        "producao": [{"sistema_id": li.get("sistema_id"), "nome": nomes.get(li.get("sistema_id"), "?"),
                      "comprimento_m": li.get("comprimento_m"), "quantidade": li.get("quantidade")}
                     for li in paginacao.get("producao") or []],
    }


def upgrade() -> None:
    with op.batch_alter_table("orcamentos") as t:
        t.add_column(sa.Column("resumo", sa.JSON, nullable=True))
        t.add_column(sa.Column("status_em", sa.DateTime(timezone=True), nullable=True))

    conexao = op.get_bind()
    orcamentos = sa.table("orcamentos", sa.column("id", sa.Integer), sa.column("dados", sa.JSON),
                          sa.column("resumo", sa.JSON))
    for oid, dados in conexao.execute(sa.select(orcamentos.c.id, orcamentos.c.dados)).all():
        if isinstance(dados, str):
            dados = json.loads(dados)
        conexao.execute(orcamentos.update().where(orcamentos.c.id == oid).values(resumo=_resumir(dados or {})))
    conexao.execute(sa.text("UPDATE orcamentos SET status_em = atualizado_em"))

    with op.batch_alter_table("orcamentos") as t:
        t.alter_column("resumo", existing_type=sa.JSON, nullable=False)
        t.alter_column("status_em", existing_type=sa.DateTime(timezone=True), nullable=False)
        t.create_index("ix_orcamentos_empresa_status", ["empresa_id", "status"])


def downgrade() -> None:
    with op.batch_alter_table("orcamentos") as t:
        t.drop_index("ix_orcamentos_empresa_status")
        t.drop_column("status_em")
        t.drop_column("resumo")
