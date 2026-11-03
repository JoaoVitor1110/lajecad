"""Projetos (ordens de fabricação) emitidos a partir de orçamentos aprovados."""

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..auth import LIMITE_PROJETOS_MES, Sessao, exigir, sessao_empresa
from ..historico import STATUS_PROJETO, registrar
from ..consultas import projetos_leves, travar_empresa
from ..db import get_db
from ..models import Configuracao, Empresa, Orcamento, Projeto, Usuario, agora
from ..paginacao import resumo_vigotas
from .empresa import logo_url
from .logistica import entrega_do_projeto

router = APIRouter(prefix="/api/projetos", tags=["projetos"])

Status = Literal["emitido", "em_producao", "produzido", "cancelado"]
ATIVOS = ("emitido", "em_producao", "produzido", "entregue")
# "entregue" só é marcado pela logística, ao dar baixa na entrega
TRANSICOES = {
    "emitido": {"em_producao", "cancelado"},
    "em_producao": {"produzido", "emitido", "cancelado"},
    "produzido": {"em_producao", "cancelado"},
    "entregue": set(),
    "cancelado": set(),
}
QUANTITATIVOS = ("vigotas_un", "vigotas_ml", "blocos_un", "concreto_m3", "tela_paineis", "escoras_un")
emitir = exigir("projetos.emitir")


def cota(db: Session, empresa_id: int) -> dict:
    """Projetos emitidos no mês corrente e quantos o plano ainda permite."""
    empresa = db.get(Empresa, empresa_id)
    hoje = datetime.now(timezone.utc)
    inicio_mes = datetime(hoje.year, hoje.month, 1, tzinfo=timezone.utc)
    usados = (db.query(func.count(Projeto.id))
              .filter(Projeto.empresa_id == empresa_id, Projeto.criado_em >= inicio_mes).scalar())
    limite = LIMITE_PROJETOS_MES.get(empresa.plano)
    return {"plano": empresa.plano, "limite": limite, "usados": usados,
            "restantes": None if limite is None else max(0, limite - usados)}


def _dados_com_planta(db: Session, p: Projeto) -> dict:
    """Dados do projeto com a planta, que vem do orçamento: enquanto há projeto ativo o orçamento não pode ser editado,
    então a planta é a mesma, sem guardar uma cópia por projeto (o que dobrava o banco e os backups)."""
    planta = p.planta if p.planta is not None else db.query(Orcamento.planta).filter(Orcamento.id == p.orcamento_id).scalar()
    return {**(p.dados or {}), "planta": planta}


def situacao_orcamento(db: Session, o: Orcamento) -> dict:
    """Quanto do orçamento já virou projeto e o que falta emitir."""
    projetos = projetos_leves(db, Projeto.orcamento_id == o.id)
    emitidos = {}
    for p in projetos:
        if p.status in ATIVOS:
            for pid in p.paineis:
                emitidos[pid] = p.numero
    paineis = ((o.dados or {}).get("paginacao") or {}).get("paineis") or []
    area_emitida = sum(p.area_m2 for p in projetos if p.status in ATIVOS)
    return {
        "area_emitida_m2": round(area_emitida, 2),
        "saldo_m2": round(max(0.0, sum((p.get("resultado") or {}).get("area_m2", 0) for p in paineis
                                       if p.get("id") not in emitidos)), 2),
        "ambientes_restantes": sum(1 for p in paineis if p.get("id") not in emitidos),
        "paineis_emitidos": emitidos,
        "projetos": [_resumo(p) for p in projetos],
    }


def _resumo(p: Projeto, autor: str | None = None) -> dict:
    orc = (p.dados or {}).get("orcamento") or {}
    return {
        "id": p.id, "numero": p.numero, "status": p.status, "area_m2": p.area_m2, "orcamento_id": p.orcamento_id,
        "orcamento_numero": orc.get("numero"), "cliente": orc.get("cliente", ""), "obra": orc.get("obra", ""),
        "ambientes": len(p.paineis), "autor": autor, "observacoes": p.observacoes,
        "criado_em": p.criado_em.isoformat(), "status_em": p.status_em.isoformat(),
    }


def _projeto(db: Session, sessao: Sessao, projeto_id: int) -> Projeto:
    p = db.get(Projeto, projeto_id)
    if p is None or p.empresa_id != sessao.empresa_id:
        raise HTTPException(404, "Projeto não encontrado.")
    return p


@router.get("/cota")
def ver_cota(sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    return cota(db, sessao.empresa_id)


@router.get("")
def listar(status: Status | None = None, sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    filtros = [Projeto.empresa_id == sessao.empresa_id] + ([Projeto.status == status] if status else [])
    autores = dict(db.query(Usuario.id, Usuario.nome).filter(Usuario.empresa_id == sessao.empresa_id))
    return [_resumo(p, autores.get(p.criado_por_id)) for p in projetos_leves(db, *filtros, ordem=Projeto.numero.desc())]


@router.get("/{projeto_id}")
def detalhar(projeto_id: int, sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    p = _projeto(db, sessao, projeto_id)
    autor = db.get(Usuario, p.criado_por_id) if p.criado_por_id else None
    e = entrega_do_projeto(db, p.id)
    entrega = {"id": e.id, "numero": e.numero, "status": e.status, "data": e.data.isoformat()} if e else None
    return {**_resumo(p, autor.nome if autor else None), "dados": _dados_com_planta(db, p), "entrega": entrega}


class Emissao(BaseModel):
    orcamento_id: int
    paineis: list[str] = Field(min_length=1)
    observacoes: str = Field(default="", max_length=2000)


@router.post("")
def emitir_projeto(dados: Emissao, sessao: Sessao = Depends(emitir), db: Session = Depends(get_db)):
    travar_empresa(db, sessao.empresa_id)
    o = db.get(Orcamento, dados.orcamento_id)
    if o is None or o.empresa_id != sessao.empresa_id:
        raise HTTPException(404, "Orçamento não encontrado.")
    if o.status != "aprovado":
        raise HTTPException(409, "Aprove o orçamento antes de emitir o projeto.")

    todos = {p["id"]: p for p in ((o.dados or {}).get("paginacao") or {}).get("paineis") or []}
    faltando = [pid for pid in dados.paineis if pid not in todos]
    if faltando:
        raise HTTPException(422, "Alguns ambientes não existem neste orçamento.")
    ja_emitidos = situacao_orcamento(db, o)["paineis_emitidos"]
    repetidos = [todos[pid]["nome"] for pid in dados.paineis if pid in ja_emitidos]
    if repetidos:
        raise HTTPException(409, f"Já emitido em outro projeto: {', '.join(repetidos)}. Cancele aquele projeto "
                                 "para emitir de novo.")
    c = cota(db, sessao.empresa_id)
    if c["restantes"] == 0:
        raise HTTPException(409, f"O plano {c['plano']} permite {c['limite']} projetos por mês e todos já foram "
                                 "emitidos. Fale com o LajeCAD para mudar de plano.")

    selecionados = [todos[pid] for pid in dados.paineis]
    origem = o.dados or {}
    config = db.query(Configuracao).filter(Configuracao.empresa_id == sessao.empresa_id).one().dados
    comodos = [c for c in origem.get("comodos") or [] if c.get("id") in dados.paineis]
    conteudo = {
        "tipo": origem.get("tipo", "planta"),
        "orcamento": {"id": o.id, "numero": o.numero, "cliente": o.cliente, "obra": o.obra, "cidade": o.cidade,
                      "telefone": o.telefone},
        "comodos": comodos,
        "sistemas": origem.get("sistemas") or [],
        "paineis": selecionados,
        "producao": resumo_vigotas(selecionados),
        "quantitativos": {q: round(sum((p.get("resultado") or {}).get("quantitativos", {}).get(q, 0)
                                       for p in selecionados), 3) for q in QUANTITATIVOS},
        "avisos": [f"{p['nome']}: {a}" for p in selecionados for a in (p.get("resultado") or {}).get("avisos", [])],
        "config": {"fabrica": config.get("fabrica", {}),
                   "logo_url": logo_url(db.get(Empresa, sessao.empresa_id))},
    }
    area = round(sum((p.get("resultado") or {}).get("area_m2", 0) for p in selecionados), 2)

    for _tentativa in range(3):
        numero = (db.query(func.max(Projeto.numero)).filter(Projeto.empresa_id == sessao.empresa_id)
                  .scalar() or 0) + 1
        p = Projeto(empresa_id=sessao.empresa_id, numero=numero, orcamento_id=o.id, criado_por_id=sessao.usuario.id,
                    status="emitido", area_m2=area, paineis=list(dados.paineis), dados=conteudo,
                    observacoes=dados.observacoes.strip(), criado_em=agora(), status_em=agora())
        db.add(p)
        try:
            db.flush()
            texto = f"Emitiu o projeto P-{numero:04d} ({len(dados.paineis)} ambiente{'s' if len(dados.paineis) != 1 else ''}, {area:.2f} m²)"
            registrar(db, sessao, "projeto", p.id, "emitiu", f"{texto} do orçamento #{o.numero:04d}".replace(".", ",", 1),
                      {"orcamento_id": o.id, "paineis": list(dados.paineis)})
            registrar(db, sessao, "orcamento", o.id, "emitiu_projeto", texto.replace(".", ",", 1), {"projeto_id": p.id})
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        return {**_resumo(p, sessao.usuario.nome), "dados": _dados_com_planta(db, p)}
    raise HTTPException(409, "Não foi possível numerar o projeto. Tente emitir de novo.")


class NovoStatus(BaseModel):
    status: Status


@router.patch("/{projeto_id}/status")
def mudar_status(projeto_id: int, dados: NovoStatus, sessao: Sessao = Depends(emitir), db: Session = Depends(get_db)):
    p = _projeto(db, sessao, projeto_id)
    if dados.status != p.status:
        if p.status == "entregue":
            raise HTTPException(409, "Este projeto já foi entregue. Para mudar, desfaça a baixa na entrega.")
        e = entrega_do_projeto(db, p.id)
        if dados.status == "cancelado" and e is not None:
            raise HTTPException(409, f"O projeto está na entrega E-{e.numero:04d}. Cancele ou altere a entrega antes.")
        if dados.status not in TRANSICOES[p.status]:
            raise HTTPException(409, "Essa mudança de situação não é permitida para este projeto.")
        registrar(db, sessao, "projeto", p.id, "situacao",
                  f"Mudou a situação: {STATUS_PROJETO[p.status]} → {STATUS_PROJETO[dados.status]}",
                  {"de": p.status, "para": dados.status})
        if dados.status == "cancelado":
            registrar(db, sessao, "orcamento", p.orcamento_id, "cancelou_projeto", f"Cancelou o projeto P-{p.numero:04d}",
                      {"projeto_id": p.id})
        p.status = dados.status
        p.status_em = agora()
        db.commit()
    return _resumo(p)
