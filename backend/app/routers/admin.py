"""Área do administrador do LajeCAD: fábricas clientes, planos e acesso para suporte."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth import Sessao, criar_token, exigir_superadmin
from ..contas import convidar
from ..db import get_db
from ..models import Empresa, Orcamento, Usuario
from ..seed import provisionar_empresa
from .auth import perfil

router = APIRouter(prefix="/api/admin", tags=["admin"])

Plano = Literal["basico", "profissional", "fabrica"]


def _resumo(e: Empresa, usuarios: int, orcamentos: int) -> dict:
    return {"id": e.id, "nome": e.nome, "cnpj": e.cnpj, "plano": e.plano, "ativa": e.ativa,
            "criado_em": e.criado_em.isoformat(), "usuarios": usuarios, "orcamentos": orcamentos}


@router.get("/empresas")
def listar(_: Sessao = Depends(exigir_superadmin), db: Session = Depends(get_db)):
    usuarios = dict(db.query(Usuario.empresa_id, func.count()).filter(Usuario.ativo.is_(True))
                    .group_by(Usuario.empresa_id).all())
    orcamentos = dict(db.query(Orcamento.empresa_id, func.count()).group_by(Orcamento.empresa_id).all())
    return [_resumo(e, usuarios.get(e.id, 0), orcamentos.get(e.id, 0))
            for e in db.query(Empresa).order_by(Empresa.nome)]


class NovaEmpresa(BaseModel):
    nome: str = Field(min_length=2, max_length=160)
    cnpj: str = Field(default="", max_length=20)
    plano: Plano = "basico"
    dono_nome: str = Field(min_length=1, max_length=160)
    dono_email: str = Field(min_length=3, max_length=254)


@router.post("/empresas")
def criar(dados: NovaEmpresa, _: Sessao = Depends(exigir_superadmin), db: Session = Depends(get_db)):
    empresa = provisionar_empresa(db, dados.nome, dados.cnpj, dados.plano)
    dono, token = convidar(db, empresa, dados.dono_nome, dados.dono_email, "dono")
    db.commit()
    return {"empresa": _resumo(empresa, 1, 0), "dono_email": dono.email, "token": token}


class AlteraEmpresa(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=160)
    cnpj: str | None = Field(default=None, max_length=20)
    plano: Plano | None = None
    ativa: bool | None = None


@router.patch("/empresas/{empresa_id}")
def alterar(empresa_id: int, dados: AlteraEmpresa, _: Sessao = Depends(exigir_superadmin),
            db: Session = Depends(get_db)):
    e = db.get(Empresa, empresa_id)
    if e is None:
        raise HTTPException(404, "Empresa não encontrada.")
    for campo, valor in dados.model_dump(exclude_none=True).items():
        setattr(e, campo, valor.strip() if isinstance(valor, str) else valor)
    db.commit()
    usuarios = db.query(Usuario).filter(Usuario.empresa_id == e.id, Usuario.ativo.is_(True)).count()
    return _resumo(e, usuarios, db.query(Orcamento).filter(Orcamento.empresa_id == e.id).count())


@router.post("/empresas/{empresa_id}/acessar")
def acessar(empresa_id: int, sessao: Sessao = Depends(exigir_superadmin), db: Session = Depends(get_db)):
    """Entra na fábrica como dono, para suporte. A sessão continua sendo do administrador."""
    if db.get(Empresa, empresa_id) is None:
        raise HTTPException(404, "Empresa não encontrada.")
    return {"token": criar_token(sessao.usuario, empresa_id), **perfil(sessao.usuario, db, empresa_id)}


@router.post("/sair-da-empresa")
def sair(sessao: Sessao = Depends(exigir_superadmin), db: Session = Depends(get_db)):
    return {"token": criar_token(sessao.usuario), **perfil(sessao.usuario, db)}
