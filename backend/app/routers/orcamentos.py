from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import usuario_atual
from ..db import get_db
from ..models import Orcamento

router = APIRouter(prefix="/api/orcamentos", tags=["orcamentos"], dependencies=[Depends(usuario_atual)])

Status = Literal["rascunho", "enviado", "aprovado", "perdido"]


class OrcamentoEntrada(BaseModel):
    cliente: str
    obra: str = ""
    cidade: str = ""
    telefone: str = ""
    status: Status = "rascunho"
    area_m2: float = 0
    total: float = 0
    dados: dict = {}


class StatusEntrada(BaseModel):
    status: Status


def _resumo(o: Orcamento) -> dict:
    return {
        "id": o.id, "cliente": o.cliente, "obra": o.obra, "cidade": o.cidade, "telefone": o.telefone,
        "status": o.status, "area_m2": o.area_m2, "total": o.total,
        "criado_em": o.criado_em.isoformat(), "atualizado_em": o.atualizado_em.isoformat(),
    }


@router.get("")
def listar(db: Session = Depends(get_db)):
    return [_resumo(o) for o in db.query(Orcamento).order_by(Orcamento.id.desc())]


@router.get("/{orcamento_id}")
def detalhar(orcamento_id: int, db: Session = Depends(get_db)):
    o = db.get(Orcamento, orcamento_id)
    if o is None:
        raise HTTPException(404, "Orçamento não encontrado.")
    return {**_resumo(o), "dados": o.dados}


@router.post("")
def criar(dados: OrcamentoEntrada, db: Session = Depends(get_db)):
    o = Orcamento(**dados.model_dump())
    db.add(o)
    db.commit()
    return {**_resumo(o), "dados": o.dados}


@router.put("/{orcamento_id}")
def atualizar(orcamento_id: int, dados: OrcamentoEntrada, db: Session = Depends(get_db)):
    o = db.get(Orcamento, orcamento_id)
    if o is None:
        raise HTTPException(404, "Orçamento não encontrado.")
    for k, v in dados.model_dump().items():
        setattr(o, k, v)
    db.commit()
    return {**_resumo(o), "dados": o.dados}


@router.patch("/{orcamento_id}/status")
def mudar_status(orcamento_id: int, dados: StatusEntrada, db: Session = Depends(get_db)):
    o = db.get(Orcamento, orcamento_id)
    if o is None:
        raise HTTPException(404, "Orçamento não encontrado.")
    o.status = dados.status
    db.commit()
    return _resumo(o)


@router.delete("/{orcamento_id}")
def excluir(orcamento_id: int, db: Session = Depends(get_db)):
    o = db.get(Orcamento, orcamento_id)
    if o is None:
        raise HTTPException(404, "Orçamento não encontrado.")
    db.delete(o)
    db.commit()
    return {"ok": True}
