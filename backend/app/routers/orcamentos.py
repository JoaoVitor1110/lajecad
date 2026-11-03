from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, defer

from ..auth import Sessao, exigir, sessao_empresa
from ..clientes import vincular
from ..consultas import com_planta, separar_planta
from ..dinheiro import arredondar
from ..historico import STATUS_ORCAMENTO, diferencas, frase_mudancas, moeda, registrar
from ..db import get_db
from ..models import EntregaProjeto, Orcamento, Projeto, Usuario, agora
from ..resumo import resumir
from .projetos import ATIVOS, situacao_orcamento

router = APIRouter(prefix="/api/orcamentos", tags=["orcamentos"])

# campos acompanhados no histórico da edição
ROTULOS = {"cliente": "cliente", "telefone": "telefone", "obra": "obra", "cidade": "cidade", "area_m2": "área",
           "total": "total", "status": "situação"}

Status = Literal["rascunho", "enviado", "aprovado", "perdido"]
editar = exigir("orcamentos.editar")


class OrcamentoEntrada(BaseModel):
    cliente: str = Field(max_length=160)
    obra: str = Field(default="", max_length=160)
    cidade: str = Field(default="", max_length=120)
    telefone: str = Field(default="", max_length=40)
    status: Status = "rascunho"
    area_m2: float = Field(default=0, ge=0)
    total: float = Field(default=0, ge=0)
    dados: dict = {}
    cliente_id: int | None = None  # escolhido na lista; sem ele, acha ou cria pelo nome e telefone

    @field_validator("cliente")
    @classmethod
    def _cliente(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Informe o nome do cliente.")
        return v.strip()

    @field_validator("total")
    @classmethod
    def _centavos(cls, v: float) -> float:
        return arredondar(v)


class StatusEntrada(BaseModel):
    status: Status


def _resumo(o: Orcamento, autor: str | None = None) -> dict:
    return {
        "id": o.id, "numero": o.numero, "cliente": o.cliente, "cliente_id": o.cliente_id, "obra": o.obra, "cidade": o.cidade,
        "telefone": o.telefone, "status": o.status, "area_m2": o.area_m2, "total": o.total, "autor": autor,
        "criado_em": o.criado_em.isoformat(), "atualizado_em": o.atualizado_em.isoformat(),
    }


def _orcamento(db: Session, sessao: Sessao, orcamento_id: int) -> Orcamento:
    o = db.get(Orcamento, orcamento_id)
    if o is None or o.empresa_id != sessao.empresa_id:
        raise HTTPException(404, "Orçamento não encontrado.")
    return o


def _autor(db: Session, o: Orcamento) -> str | None:
    u = db.get(Usuario, o.criado_por_id) if o.criado_por_id else None
    return u.nome if u else None


@router.get("")
def listar(sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    # a lista não precisa da planta (centenas de KB por orçamento)
    linhas = (db.query(Orcamento, Usuario.nome).options(defer(Orcamento.dados), defer(Orcamento.resumo))
              .outerjoin(Usuario, Usuario.id == Orcamento.criado_por_id)
              .filter(Orcamento.empresa_id == sessao.empresa_id)
              .order_by(Orcamento.numero.desc()))
    return [_resumo(o, autor) for o, autor in linhas]


@router.get("/{orcamento_id}")
def detalhar(orcamento_id: int, sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    o = _orcamento(db, sessao, orcamento_id)
    return {**_resumo(o, _autor(db, o)), "dados": com_planta(o), "situacao": situacao_orcamento(db, o)}


def _tem_projeto_ativo(db: Session, o: Orcamento) -> bool:
    return db.query(func.count(Projeto.id)).filter(Projeto.orcamento_id == o.id, Projeto.status.in_(ATIVOS)).scalar() > 0


@router.post("")
def criar(dados: OrcamentoEntrada, sessao: Sessao = Depends(editar), db: Session = Depends(get_db)):
    for _tentativa in range(3):  # dois usuários salvando ao mesmo tempo podem disputar o mesmo número
        numero = (db.query(func.max(Orcamento.numero)).filter(Orcamento.empresa_id == sessao.empresa_id)
                  .scalar() or 0) + 1
        cliente = vincular(db, sessao.empresa_id, dados.cliente, dados.telefone, dados.cidade, dados.cliente_id)
        conteudo, planta = separar_planta(dados.dados)
        o = Orcamento(empresa_id=sessao.empresa_id, numero=numero, criado_por_id=sessao.usuario.id,
                      resumo=resumir(dados.dados), status_em=agora(),
                      **{**dados.model_dump(), "dados": conteudo, "planta": planta, "cliente_id": cliente.id if cliente else None})
        db.add(o)
        try:
            db.flush()
            registrar(db, sessao, "orcamento", o.id, "criou",
                      f"Criou o orçamento #{numero:04d} para {o.cliente} · {moeda(o.total)}",
                      {"total": o.total, "area_m2": o.area_m2})
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        return {**_resumo(o, sessao.usuario.nome), "dados": com_planta(o)}
    raise HTTPException(409, "Não foi possível numerar o orçamento. Tente salvar de novo.")


@router.put("/{orcamento_id}")
def atualizar(orcamento_id: int, dados: OrcamentoEntrada, sessao: Sessao = Depends(editar),
              db: Session = Depends(get_db)):
    o = _orcamento(db, sessao, orcamento_id)
    if _tem_projeto_ativo(db, o):
        raise HTTPException(409, "Este orçamento já tem projeto emitido. Cancele o projeto para alterar o orçamento.")
    if dados.status != o.status:
        o.status_em = agora()
    antes = {k: getattr(o, k) for k in ROTULOS}
    dados_antes = o.dados
    for k, v in dados.model_dump().items():
        setattr(o, k, v)
    o.dados, o.planta = separar_planta(dados.dados)
    cliente = vincular(db, sessao.empresa_id, dados.cliente, dados.telefone, dados.cidade, dados.cliente_id)
    o.cliente_id = cliente.id if cliente else None
    o.resumo = resumir(dados.dados)
    mudou = diferencas(antes, {k: getattr(o, k) for k in ROTULOS}, ROTULOS)
    outros = (dados_antes or {}).get("paginacao") != dados.dados.get("paginacao") or \
        (dados_antes or {}).get("opcoes") != dados.dados.get("opcoes")
    if mudou or outros:
        partes = frase_mudancas(mudou, ROTULOS) + (", lajes ou condições" if outros else "")
        texto = f"Editou o orçamento: {partes.lstrip(', ')}"
        if "total" in mudou:
            texto += f" ({moeda(mudou['total']['de'] or 0)} → {moeda(mudou['total']['para'] or 0)})"
        registrar(db, sessao, "orcamento", o.id, "editou", texto, mudou)
    db.commit()
    return {**_resumo(o, _autor(db, o)), "dados": com_planta(o)}


@router.patch("/{orcamento_id}/status")
def mudar_status(orcamento_id: int, dados: StatusEntrada, sessao: Sessao = Depends(editar),
                 db: Session = Depends(get_db)):
    o = _orcamento(db, sessao, orcamento_id)
    if dados.status != o.status and o.status == "aprovado" and _tem_projeto_ativo(db, o):
        raise HTTPException(409, "Este orçamento já tem projeto emitido. Cancele o projeto para mudar a situação.")
    if dados.status != o.status:
        registrar(db, sessao, "orcamento", o.id, "situacao",
                  f"Mudou a situação: {STATUS_ORCAMENTO[o.status]} → {STATUS_ORCAMENTO[dados.status]}",
                  {"de": o.status, "para": dados.status})
        o.status = dados.status
        o.status_em = agora()
    db.commit()
    return _resumo(o, _autor(db, o))


@router.delete("/{orcamento_id}")
def excluir(orcamento_id: int, sessao: Sessao = Depends(editar), db: Session = Depends(get_db)):
    o = _orcamento(db, sessao, orcamento_id)
    if _tem_projeto_ativo(db, o):
        raise HTTPException(409, "Este orçamento tem projeto emitido. Cancele o projeto antes de excluir.")
    # projetos cancelados podem ter estado numa entrega (também cancelada): o vínculo sai antes do projeto
    ids = [i for (i,) in db.query(Projeto.id).filter(Projeto.orcamento_id == o.id)]
    if ids:
        db.query(EntregaProjeto).filter(EntregaProjeto.projeto_id.in_(ids)).delete(synchronize_session=False)
    db.query(Projeto).filter(Projeto.orcamento_id == o.id).delete(synchronize_session=False)
    registrar(db, sessao, "orcamento", o.id, "excluiu", f"Excluiu o orçamento #{o.numero:04d} de {o.cliente} · {moeda(o.total)}",
              {"numero": o.numero, "cliente": o.cliente, "total": o.total})
    db.delete(o)
    db.commit()
    return {"ok": True}
