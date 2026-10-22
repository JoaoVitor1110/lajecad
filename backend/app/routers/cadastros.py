from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import Sessao, exigir, sessao_empresa
from ..db import get_db
from ..models import Configuracao, Empresa, SistemaLaje
from ..seed import CONFIG_PADRAO
from .empresa import logo_url

router = APIRouter(prefix="/api", tags=["cadastros"])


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
    peso_vigota_kg_m: float = 10.5
    peso_bloco_kg: float = 0.35
    ativo: int = 1


def _dict(s: SistemaLaje) -> dict:
    return {c.name: getattr(s, c.name) for c in SistemaLaje.__table__.columns if c.name != "empresa_id"}


def _sistema(db: Session, sessao: Sessao, sistema_id: int) -> SistemaLaje:
    s = db.get(SistemaLaje, sistema_id)
    if s is None or s.empresa_id != sessao.empresa_id:
        raise HTTPException(404, "Sistema não encontrado.")
    return s


def _configuracao(db: Session, sessao: Sessao) -> Configuracao:
    return db.query(Configuracao).filter(Configuracao.empresa_id == sessao.empresa_id).one()


@router.get("/sistemas")
def listar_sistemas(sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    consulta = (db.query(SistemaLaje).filter(SistemaLaje.empresa_id == sessao.empresa_id)
                .order_by(SistemaLaje.altura_cm, SistemaLaje.nome))
    return [_dict(s) for s in consulta]


@router.post("/sistemas")
def criar_sistema(dados: SistemaEntrada, sessao: Sessao = Depends(exigir("precos.editar")),
                  db: Session = Depends(get_db)):
    s = SistemaLaje(empresa_id=sessao.empresa_id, **dados.model_dump())
    db.add(s)
    db.commit()
    return _dict(s)


@router.put("/sistemas/{sistema_id}")
def atualizar_sistema(sistema_id: int, dados: SistemaEntrada, sessao: Sessao = Depends(exigir("precos.editar")),
                      db: Session = Depends(get_db)):
    s = _sistema(db, sessao, sistema_id)
    for k, v in dados.model_dump().items():
        setattr(s, k, v)
    db.commit()
    return _dict(s)


@router.delete("/sistemas/{sistema_id}")
def excluir_sistema(sistema_id: int, sessao: Sessao = Depends(exigir("precos.editar")),
                    db: Session = Depends(get_db)):
    s = _sistema(db, sessao, sistema_id)
    s.ativo = 0  # mantém o histórico dos orçamentos antigos
    db.commit()
    return {"ok": True}


@router.get("/configuracao")
def ler_configuracao(sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    return _com_logo(db, sessao, _configuracao(db, sessao).dados)


def _com_logo(db: Session, sessao: Sessao, dados: dict) -> dict:
    # campos novos (de versões mais recentes) aparecem com o valor padrão em configurações antigas
    completos = {secao: {**padrao, **dados.get(secao, {})} for secao, padrao in CONFIG_PADRAO.items()}
    # o logo fica na empresa; a configuração devolve só o endereço dele
    return {**dados, **completos, "logo_url": logo_url(db.get(Empresa, sessao.empresa_id))}


@router.put("/configuracao")
def salvar_configuracao(dados: dict, sessao: Sessao = Depends(exigir("config.editar")),
                        db: Session = Depends(get_db)):
    cfg = _configuracao(db, sessao)
    cfg.dados = {k: v for k, v in dados.items() if k != "logo_url"}
    db.commit()
    return _com_logo(db, sessao, cfg.dados)
