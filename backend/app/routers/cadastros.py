from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import usuario_atual
from ..db import get_db
from ..models import Configuracao, SistemaLaje

router = APIRouter(prefix="/api", tags=["cadastros"], dependencies=[Depends(usuario_atual)])


class SistemaEntrada(BaseModel):
    nome: str
    altura_cm: float
    enchimento: str
    intereixo_m: float
    comp_bloco_m: float
    consumo_concreto_m3m2: float
    vao_max_m: float
    preco_vigota_m: float
    preco_bloco_un: float
    ativo: int = 1


def _dict(s: SistemaLaje) -> dict:
    return {c.name: getattr(s, c.name) for c in SistemaLaje.__table__.columns}


@router.get("/sistemas")
def listar_sistemas(db: Session = Depends(get_db)):
    return [_dict(s) for s in db.query(SistemaLaje).order_by(SistemaLaje.altura_cm, SistemaLaje.nome)]


@router.post("/sistemas")
def criar_sistema(dados: SistemaEntrada, db: Session = Depends(get_db)):
    s = SistemaLaje(**dados.model_dump())
    db.add(s)
    db.commit()
    return _dict(s)


@router.put("/sistemas/{sistema_id}")
def atualizar_sistema(sistema_id: int, dados: SistemaEntrada, db: Session = Depends(get_db)):
    s = db.get(SistemaLaje, sistema_id)
    if s is None:
        raise HTTPException(404, "Sistema não encontrado.")
    for k, v in dados.model_dump().items():
        setattr(s, k, v)
    db.commit()
    return _dict(s)


@router.delete("/sistemas/{sistema_id}")
def excluir_sistema(sistema_id: int, db: Session = Depends(get_db)):
    s = db.get(SistemaLaje, sistema_id)
    if s is None:
        raise HTTPException(404, "Sistema não encontrado.")
    s.ativo = 0  # mantém o histórico dos orçamentos antigos
    db.commit()
    return {"ok": True}


@router.get("/configuracao")
def ler_configuracao(db: Session = Depends(get_db)):
    return db.get(Configuracao, 1).dados


@router.put("/configuracao")
def salvar_configuracao(dados: dict, db: Session = Depends(get_db)):
    cfg = db.get(Configuracao, 1)
    cfg.dados = dados
    db.commit()
    return cfg.dados
