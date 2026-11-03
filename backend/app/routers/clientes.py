"""Cadastro de clientes: lista com busca, histórico (orçamentos, projetos, entregas) e edição."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import case, func, or_
from sqlalchemy.orm import Session

from ..auth import Sessao, exigir, sessao_empresa
from ..clientes import chave
from ..historico import diferencas, registrar
from ..db import get_db
from ..models import Cliente, Entrega, EntregaProjeto, Orcamento, Projeto

router = APIRouter(prefix="/api/clientes", tags=["clientes"])
editar = exigir("orcamentos.editar")


class ClienteEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=160)
    telefone: str = Field(default="", max_length=40)
    email: str = Field(default="", max_length=160)
    cidade: str = Field(default="", max_length=120)
    observacoes: str = Field(default="", max_length=2000)


def _cliente(db: Session, sessao: Sessao, cliente_id: int) -> Cliente:
    c = db.get(Cliente, cliente_id)
    if c is None or c.empresa_id != sessao.empresa_id:
        raise HTTPException(404, "Cliente não encontrado.")
    return c


def _dados(c: Cliente) -> dict:
    return {"id": c.id, "nome": c.nome, "telefone": c.telefone, "email": c.email, "cidade": c.cidade,
            "observacoes": c.observacoes, "criado_em": c.criado_em.isoformat()}


@router.get("")
def listar(q: str = "", limite: int = 200, sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    """Clientes com o resumo dos orçamentos. `q` procura no nome, telefone e cidade."""
    resumo = (db.query(Orcamento.cliente_id,
                       func.count(Orcamento.id).label("orcamentos"),
                       func.coalesce(func.sum(case((Orcamento.status == "aprovado", Orcamento.total), else_=0)), 0).label("vendido"),
                       func.max(Orcamento.criado_em).label("ultimo"))
              .filter(Orcamento.empresa_id == sessao.empresa_id, Orcamento.cliente_id.isnot(None))
              .group_by(Orcamento.cliente_id).subquery())
    consulta = (db.query(Cliente, resumo.c.orcamentos, resumo.c.vendido, resumo.c.ultimo)
                .outerjoin(resumo, resumo.c.cliente_id == Cliente.id)
                .filter(Cliente.empresa_id == sessao.empresa_id))
    termo, digitos = chave(q, q)
    if termo:
        # colunas já sem acento e sem maiúsculas: o banco filtra igual no SQLite e no PostgreSQL
        achou = [Cliente.nome_busca.contains(termo, autoescape=True), Cliente.cidade_busca.contains(termo, autoescape=True)]
        if len(digitos) >= 3:
            achou.append(Cliente.telefone_digitos.contains(digitos, autoescape=True))
        consulta = consulta.filter(or_(*achou))
    linhas = (consulta.order_by(resumo.c.ultimo.desc().nulls_last(), Cliente.nome_busca, Cliente.id)
              .limit(max(1, min(limite, 1000))).all())
    return [{**_dados(c), "orcamentos": n or 0, "vendido": float(v or 0), "ultimo_orcamento": u.isoformat() if u else None}
            for c, n, v, u in linhas]


@router.get("/{cliente_id}")
def detalhar(cliente_id: int, sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    c = _cliente(db, sessao, cliente_id)
    orcamentos = (db.query(Orcamento.id, Orcamento.numero, Orcamento.obra, Orcamento.status, Orcamento.area_m2,
                           Orcamento.total, Orcamento.criado_em)
                  .filter(Orcamento.empresa_id == sessao.empresa_id, Orcamento.cliente_id == c.id)
                  .order_by(Orcamento.criado_em.desc()).all())
    ids = [o.id for o in orcamentos]
    projetos = (db.query(Projeto.id, Projeto.numero, Projeto.orcamento_id, Projeto.status, Projeto.area_m2, Projeto.criado_em)
                .filter(Projeto.empresa_id == sessao.empresa_id, Projeto.orcamento_id.in_(ids))
                .order_by(Projeto.criado_em.desc()).all()) if ids else []
    entregas = (db.query(Entrega.id, Entrega.numero, Entrega.status, Entrega.data, Entrega.peso_kg).distinct()
                .join(EntregaProjeto, EntregaProjeto.entrega_id == Entrega.id)
                .filter(Entrega.empresa_id == sessao.empresa_id, EntregaProjeto.projeto_id.in_([p.id for p in projetos]))
                .order_by(Entrega.data.desc()).all()) if projetos else []
    aprovados = [o for o in orcamentos if o.status == "aprovado"]
    return {
        **_dados(c),
        "resumo": {"orcamentos": len(orcamentos), "aprovados": len(aprovados),
                   "vendido": sum(o.total for o in aprovados), "area_vendida_m2": sum(o.area_m2 for o in aprovados)},
        "orcamentos": [{"id": o.id, "numero": o.numero, "obra": o.obra, "status": o.status, "area_m2": o.area_m2,
                        "total": o.total, "criado_em": o.criado_em.isoformat()} for o in orcamentos],
        "projetos": [{"id": p.id, "numero": p.numero, "orcamento_id": p.orcamento_id, "status": p.status,
                      "area_m2": p.area_m2, "criado_em": p.criado_em.isoformat()} for p in projetos],
        "entregas": [{"id": e.id, "numero": e.numero, "status": e.status, "data": e.data.isoformat(), "peso_kg": e.peso_kg}
                     for e in entregas],
    }


@router.post("")
def criar(dados: ClienteEntrada, sessao: Sessao = Depends(editar), db: Session = Depends(get_db)):
    c = Cliente(empresa_id=sessao.empresa_id, **{**dados.model_dump(), "nome": " ".join(dados.nome.split())})
    db.add(c)
    db.flush()
    registrar(db, sessao, "cliente", c.id, "criou", f"Cadastrou o cliente {c.nome}")
    db.commit()
    return _dados(c)


@router.put("/{cliente_id}")
def atualizar(cliente_id: int, dados: ClienteEntrada, sessao: Sessao = Depends(editar), db: Session = Depends(get_db)):
    c = _cliente(db, sessao, cliente_id)
    antes = _dados(c)
    for k, v in dados.model_dump().items():
        setattr(c, k, " ".join(v.split()) if k == "nome" else v)
    rotulos = {"nome": "nome", "telefone": "telefone", "email": "e-mail", "cidade": "cidade", "observacoes": "observações"}
    mudou = diferencas(antes, _dados(c), rotulos)
    if mudou:
        registrar(db, sessao, "cliente", c.id, "editou", f"Editou o cliente: {', '.join(rotulos[k] for k in mudou)}", mudou)
    db.commit()
    return _dados(c)
