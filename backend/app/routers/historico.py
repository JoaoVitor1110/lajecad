"""Histórico: linha do tempo de um orçamento, projeto, entrega ou cliente, e a atividade da fábrica inteira."""

from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..auth import Sessao, exigir, sessao_empresa
from ..db import get_db
from ..models import Evento

router = APIRouter(prefix="/api/historico", tags=["historico"])

Entidade = Literal["orcamento", "projeto", "entrega", "cliente", "usuario", "sistema", "configuracao", "assinatura"]


def _dict(e: Evento) -> dict:
    return {"id": e.id, "entidade": e.entidade, "entidade_id": e.entidade_id, "acao": e.acao, "resumo": e.resumo,
            "usuario": e.usuario_nome, "criado_em": e.criado_em.isoformat()}


@router.get("/{entidade}/{entidade_id}")
def linha_do_tempo(entidade: Entidade, entidade_id: int, sessao: Sessao = Depends(sessao_empresa),
                   db: Session = Depends(get_db)):
    eventos = (db.query(Evento)
               .filter(Evento.empresa_id == sessao.empresa_id, Evento.entidade == entidade, Evento.entidade_id == entidade_id)
               .order_by(Evento.criado_em.desc(), Evento.id.desc()).limit(200).all())
    return [_dict(e) for e in eventos]


@router.get("")
def atividade(antes_de: int | None = None, limite: int = 50, entidade: Entidade | None = None,
              sessao: Sessao = Depends(exigir("config.editar")), db: Session = Depends(get_db)):
    """Tudo o que aconteceu na fábrica, do mais novo para o mais antigo (paginado por id). Só dono e gerente."""
    q = db.query(Evento).filter(Evento.empresa_id == sessao.empresa_id)
    if entidade:
        q = q.filter(Evento.entidade == entidade)
    if antes_de:
        q = q.filter(Evento.id < antes_de)
    eventos = q.order_by(Evento.id.desc()).limit(max(1, min(limite, 200))).all()
    return [_dict(e) for e in eventos]
