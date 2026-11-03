"""Logística: frota, equipe de entrega e entregas (romaneios) dos projetos."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, defer

from ..auth import Sessao, exigir, sessao_empresa
from ..consultas import projetos_leves, travar_empresa
from ..db import get_db
from ..historico import STATUS_ENTREGA, registrar
from ..logistica import itens_da_carga
from ..models import (Configuracao, Empresa, Entrega, EntregaProjeto, MembroEquipe, Projeto, SistemaLaje, Usuario,
                      Veiculo, agora)
from .empresa import logo_url

router = APIRouter(prefix="/api", tags=["logistica"])
editar = exigir("logistica.editar")

StatusEntrega = Literal["programada", "em_rota", "entregue", "cancelada"]
Periodo = Literal["manha", "tarde", "noite", "sabado"]
ENTREGAS_ATIVAS = ("programada", "em_rota", "entregue")
TRANSICOES = {
    "programada": {"em_rota", "entregue", "cancelada"},
    "em_rota": {"entregue", "programada", "cancelada"},
    "entregue": {"em_rota"},  # desfazer uma baixa feita por engano
    "cancelada": set(),
}


# --- frota e equipe -------------------------------------------------------------

class VeiculoEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    placa: str = Field(default="", max_length=10)
    tipo: str = Field(default="", max_length=40)
    capacidade_kg: float = Field(default=0, ge=0)
    ativo: bool = True


class MembroEntrada(BaseModel):
    nome: str = Field(min_length=1, max_length=120)
    funcao: Literal["motorista", "ajudante"] = "motorista"
    telefone: str = Field(default="", max_length=40)
    ativo: bool = True


def _veiculo_dict(v: Veiculo) -> dict:
    return {"id": v.id, "nome": v.nome, "placa": v.placa, "tipo": v.tipo, "capacidade_kg": v.capacidade_kg,
            "ativo": v.ativo}


def _membro_dict(m: MembroEquipe) -> dict:
    return {"id": m.id, "nome": m.nome, "funcao": m.funcao, "telefone": m.telefone, "ativo": m.ativo}


def _da_empresa(db: Session, modelo, obj_id: int | None, sessao: Sessao, rotulo: str):
    if obj_id is None:
        return None
    obj = db.get(modelo, obj_id)
    if obj is None or obj.empresa_id != sessao.empresa_id:
        raise HTTPException(404, f"{rotulo} não encontrado.")
    return obj


@router.get("/veiculos")
def listar_veiculos(sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    return [_veiculo_dict(v) for v in db.query(Veiculo).filter(Veiculo.empresa_id == sessao.empresa_id)
            .order_by(Veiculo.ativo.desc(), Veiculo.nome)]


@router.post("/veiculos")
def criar_veiculo(dados: VeiculoEntrada, sessao: Sessao = Depends(editar), db: Session = Depends(get_db)):
    v = Veiculo(empresa_id=sessao.empresa_id, **{**dados.model_dump(), "placa": dados.placa.upper().strip()})
    db.add(v)
    db.commit()
    return _veiculo_dict(v)


@router.put("/veiculos/{veiculo_id}")
def atualizar_veiculo(veiculo_id: int, dados: VeiculoEntrada, sessao: Sessao = Depends(editar),
                      db: Session = Depends(get_db)):
    v = _da_empresa(db, Veiculo, veiculo_id, sessao, "Veículo")
    for k, val in dados.model_dump().items():
        setattr(v, k, val.upper().strip() if k == "placa" else val)
    db.commit()
    return _veiculo_dict(v)


@router.get("/equipe")
def listar_equipe(sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    return [_membro_dict(m) for m in db.query(MembroEquipe).filter(MembroEquipe.empresa_id == sessao.empresa_id)
            .order_by(MembroEquipe.ativo.desc(), MembroEquipe.funcao.desc(), MembroEquipe.nome)]


@router.post("/equipe")
def criar_membro(dados: MembroEntrada, sessao: Sessao = Depends(editar), db: Session = Depends(get_db)):
    m = MembroEquipe(empresa_id=sessao.empresa_id, **dados.model_dump())
    db.add(m)
    db.commit()
    return _membro_dict(m)


@router.put("/equipe/{membro_id}")
def atualizar_membro(membro_id: int, dados: MembroEntrada, sessao: Sessao = Depends(editar),
                     db: Session = Depends(get_db)):
    m = _da_empresa(db, MembroEquipe, membro_id, sessao, "Pessoa")
    for k, val in dados.model_dump().items():
        setattr(m, k, val)
    db.commit()
    return _membro_dict(m)


# --- entregas ---------------------------------------------------------------------

def entrega_do_projeto(db: Session, projeto_id: int, exceto: int | None = None) -> Entrega | None:
    """Entrega programada, em rota ou feita que já leva este projeto."""
    consulta = (db.query(Entrega).join(EntregaProjeto, EntregaProjeto.entrega_id == Entrega.id)
                .filter(EntregaProjeto.projeto_id == projeto_id, Entrega.status.in_(ENTREGAS_ATIVAS)))
    if exceto is not None:
        consulta = consulta.filter(Entrega.id != exceto)
    return consulta.first()


def _projetos_da_entrega(db: Session, e: Entrega) -> list[Projeto]:
    # objetos do ORM (a baixa muda a situação deles), mas sem carregar a planta de cada um
    return (db.query(Projeto).options(defer(Projeto.dados)).join(EntregaProjeto, EntregaProjeto.projeto_id == Projeto.id)
            .filter(EntregaProjeto.entrega_id == e.id).order_by(Projeto.numero).all())


def _orcamento_do_projeto(db: Session, projeto_id: int) -> dict:
    """Cliente, obra etc. guardados no projeto, sem trazer o resto (a planta) junto."""
    return db.query(Projeto.dados["orcamento"]).filter(Projeto.id == projeto_id).scalar() or {}


def _nomes(db: Session, e: Entrega, cadastro: tuple[dict, dict] | None = None) -> dict:
    if cadastro is not None:  # lista: veículos e equipe da fábrica já carregados de uma vez
        veiculos, equipe = cadastro
        v, m = veiculos.get(e.veiculo_id), equipe.get(e.motorista_id)
        ajud = [equipe[i] for i in (e.ajudantes or []) if i in equipe]
    else:
        v = db.get(Veiculo, e.veiculo_id) if e.veiculo_id else None
        m = db.get(MembroEquipe, e.motorista_id) if e.motorista_id else None
        ajud = db.query(MembroEquipe).filter(MembroEquipe.id.in_(e.ajudantes or [])).all() if e.ajudantes else []
    return {
        "veiculo": _veiculo_dict(v) if v else None,
        "motorista": _membro_dict(m) if m else None,
        "ajudantes_nomes": [a.nome for a in ajud],
    }


def _resumo(db: Session, e: Entrega, projetos: list | None = None, orc: dict | None = None,
            cadastro: tuple[dict, dict] | None = None) -> dict:
    projetos = projetos if projetos is not None else _projetos_da_entrega(db, e)
    if orc is None:
        orc = _orcamento_do_projeto(db, projetos[0].id) if projetos else {}
    return {
        "id": e.id, "numero": e.numero, "status": e.status, "data": e.data.isoformat(), "periodo": e.periodo,
        "veiculo_id": e.veiculo_id, "motorista_id": e.motorista_id, "ajudantes": e.ajudantes or [],
        "endereco": e.endereco or {}, "contato_nome": e.contato_nome, "contato_telefone": e.contato_telefone,
        "levar": e.levar or {}, "peso_kg": e.peso_kg, "area_m2": e.area_m2, "observacoes": e.observacoes,
        "recebido_por": e.recebido_por, "cliente": orc.get("cliente", ""), "obra": orc.get("obra", ""),
        "projetos": [{"id": p.id, "numero": p.numero, "status": p.status, "area_m2": p.area_m2,
                      "orcamento_id": p.orcamento_id} for p in projetos],
        "criado_em": e.criado_em.isoformat(), "status_em": e.status_em.isoformat(),
        "entregue_em": e.entregue_em.isoformat() if e.entregue_em else None,
        **_nomes(db, e, cadastro),
    }


class EnderecoEntrada(BaseModel):
    cep: str = Field(default="", max_length=10)
    logradouro: str = Field(default="", max_length=200)
    numero: str = Field(default="", max_length=20)
    bairro: str = Field(default="", max_length=120)
    cidade: str = Field(default="", max_length=120)
    complemento: str = Field(default="", max_length=200)


class Levar(BaseModel):
    blocos: bool = True
    tela: bool = True
    escoras: bool = True


class EntregaEntrada(BaseModel):
    projetos: list[int] = Field(min_length=1)
    data: date
    periodo: Periodo = "manha"
    veiculo_id: int | None = None
    motorista_id: int | None = None
    ajudantes: list[int] = []
    endereco: EnderecoEntrada = EnderecoEntrada()
    contato_nome: str = Field(default="", max_length=160)
    contato_telefone: str = Field(default="", max_length=40)
    levar: Levar = Levar()
    observacoes: str = Field(default="", max_length=2000)


class PreviaEntrada(BaseModel):
    projetos: list[int] = []
    levar: Levar = Levar()
    data: date | None = None
    periodo: Periodo | None = None
    veiculo_id: int | None = None
    motorista_id: int | None = None
    entrega_id: int | None = None  # ao editar, não conta a própria entrega como conflito


def _carregar_projetos(db: Session, sessao: Sessao, ids: list[int], entrega_id: int | None = None) -> list[Projeto]:
    projetos = []
    for pid in dict.fromkeys(ids):
        p = db.get(Projeto, pid)
        if p is None or p.empresa_id != sessao.empresa_id:
            raise HTTPException(404, "Projeto não encontrado.")
        if p.status == "cancelado":
            raise HTTPException(409, f"O projeto P-{p.numero:04d} está cancelado.")
        outra = entrega_do_projeto(db, p.id, exceto=entrega_id)
        if outra is not None:
            raise HTTPException(409, f"O projeto P-{p.numero:04d} já está na entrega E-{outra.numero:04d}.")
        projetos.append(p)
    return projetos


def _carga(db: Session, sessao: Sessao, projetos: list[Projeto], levar: Levar) -> tuple[list[dict], float]:
    sistemas = {s.id: s for s in db.query(SistemaLaje).filter(SistemaLaje.empresa_id == sessao.empresa_id)}
    calculo = db.query(Configuracao).filter(Configuracao.empresa_id == sessao.empresa_id).one().dados.get("calculo", {})
    return itens_da_carga(projetos, sistemas, calculo, levar.model_dump())


def _avisos(db: Session, sessao: Sessao, peso: float, data_e: date | None, periodo: str | None,
            veiculo_id: int | None, motorista_id: int | None, entrega_id: int | None) -> list[str]:
    avisos = []
    veiculo = _da_empresa(db, Veiculo, veiculo_id, sessao, "Veículo")
    if veiculo and veiculo.capacidade_kg and peso > veiculo.capacidade_kg:
        avisos.append(f"A carga ({peso:,.0f} kg) passa da capacidade do {veiculo.nome} "
                      f"({veiculo.capacidade_kg:,.0f} kg). Divida em duas viagens ou use outro veículo."
                      .replace(",", "."))
    if data_e and (veiculo_id or motorista_id):
        mesmas = db.query(Entrega).filter(Entrega.empresa_id == sessao.empresa_id, Entrega.data == data_e,
                                          Entrega.status.in_(("programada", "em_rota")))
        if periodo:
            mesmas = mesmas.filter(Entrega.periodo == periodo)
        if entrega_id:
            mesmas = mesmas.filter(Entrega.id != entrega_id)
        for e in mesmas:
            if veiculo_id and e.veiculo_id == veiculo_id:
                avisos.append(f"O veículo já está na entrega E-{e.numero:04d} neste dia e período.")
            if motorista_id and e.motorista_id == motorista_id:
                avisos.append(f"O motorista já está na entrega E-{e.numero:04d} neste dia e período.")
    return avisos


@router.post("/entregas/previa")
def previa(dados: PreviaEntrada, sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    """Itens, peso e avisos para a tela de programação, antes de salvar."""
    projetos = _carregar_projetos(db, sessao, dados.projetos, dados.entrega_id) if dados.projetos else []
    itens, peso = _carga(db, sessao, projetos, dados.levar)
    return {"itens": itens, "peso_kg": peso, "area_m2": round(sum(p.area_m2 for p in projetos), 2),
            "avisos": _avisos(db, sessao, peso, dados.data, dados.periodo, dados.veiculo_id, dados.motorista_id,
                              dados.entrega_id)}


@router.get("/logistica/a-programar")
def a_programar(sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    """Projetos que ainda não têm entrega (nem programada, nem feita)."""
    com_entrega = {pid for (pid,) in db.query(EntregaProjeto.projeto_id)
                   .join(Entrega, Entrega.id == EntregaProjeto.entrega_id)
                   .filter(Entrega.empresa_id == sessao.empresa_id, Entrega.status.in_(ENTREGAS_ATIVAS))}
    projetos = projetos_leves(db, Projeto.empresa_id == sessao.empresa_id,
                              Projeto.status.in_(("emitido", "em_producao", "produzido")),
                              chaves=("orcamento", "sistemas", "producao", "paineis"))
    pendentes = [p for p in projetos if p.id not in com_entrega]
    sistemas = {s.id: s for s in db.query(SistemaLaje).filter(SistemaLaje.empresa_id == sessao.empresa_id)}
    calculo = db.query(Configuracao).filter(Configuracao.empresa_id == sessao.empresa_id).one().dados.get("calculo", {})
    saida = []
    for p in pendentes:
        orc = (p.dados or {}).get("orcamento") or {}
        _, peso = itens_da_carga([p], sistemas, calculo, {})
        saida.append({"id": p.id, "numero": p.numero, "status": p.status, "area_m2": p.area_m2, "peso_kg": peso,
                      "cliente": orc.get("cliente", ""), "obra": orc.get("obra", ""), "cidade": orc.get("cidade", ""),
                      "telefone": orc.get("telefone", ""), "orcamento_id": p.orcamento_id,
                      "criado_em": p.criado_em.isoformat()})
    return saida


@router.get("/entregas")
def listar_entregas(status: StatusEntrega | None = None, sessao: Sessao = Depends(sessao_empresa),
                    db: Session = Depends(get_db)):
    consulta = db.query(Entrega).filter(Entrega.empresa_id == sessao.empresa_id)
    if status:
        consulta = consulta.filter(Entrega.status == status)
    entregas = consulta.order_by(Entrega.data, Entrega.numero).all()
    # projetos de todas as entregas numa consulta só, sem a planta
    por_entrega: dict[int, list] = {e.id: [] for e in entregas}
    if entregas:
        for p in projetos_leves(db, EntregaProjeto.entrega_id.in_(list(por_entrega)),
                                ajustar=lambda q: q.join(EntregaProjeto, EntregaProjeto.projeto_id == Projeto.id)
                                .add_columns(EntregaProjeto.entrega_id.label("entrega_id"))):
            por_entrega[p.entrega_id].append(p)
    cadastro = ({v.id: v for v in db.query(Veiculo).filter(Veiculo.empresa_id == sessao.empresa_id)},
                {m.id: m for m in db.query(MembroEquipe).filter(MembroEquipe.empresa_id == sessao.empresa_id)})
    return [_resumo(db, e, por_entrega[e.id], (por_entrega[e.id][0].dados.get("orcamento") or {}) if por_entrega[e.id] else {},
                    cadastro) for e in entregas]


def _entrega(db: Session, sessao: Sessao, entrega_id: int) -> Entrega:
    e = db.get(Entrega, entrega_id)
    if e is None or e.empresa_id != sessao.empresa_id:
        raise HTTPException(404, "Entrega não encontrada.")
    return e


@router.get("/entregas/{entrega_id}")
def detalhar_entrega(entrega_id: int, sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    e = _entrega(db, sessao, entrega_id)
    config = db.query(Configuracao).filter(Configuracao.empresa_id == sessao.empresa_id).one().dados
    autor = db.get(Usuario, e.criado_por_id) if e.criado_por_id else None
    return {**_resumo(db, e), "itens": e.itens, "autor": autor.nome if autor else None,
            "fabrica": config.get("fabrica", {}), "logo_url": logo_url(db.get(Empresa, sessao.empresa_id))}


def _validar_equipe(db: Session, sessao: Sessao, dados: EntregaEntrada) -> None:
    v = _da_empresa(db, Veiculo, dados.veiculo_id, sessao, "Veículo")
    m = _da_empresa(db, MembroEquipe, dados.motorista_id, sessao, "Motorista")
    for aid in dados.ajudantes:
        _da_empresa(db, MembroEquipe, aid, sessao, "Ajudante")
    if v is not None and not v.ativo:
        raise HTTPException(409, "Este veículo está desativado.")
    if m is not None and not m.ativo:
        raise HTTPException(409, "Este motorista está desativado.")


def _aplicar(e: Entrega, dados: EntregaEntrada, itens: list[dict], peso: float, projetos: list[Projeto]) -> None:
    e.data, e.periodo = dados.data, dados.periodo
    e.veiculo_id, e.motorista_id, e.ajudantes = dados.veiculo_id, dados.motorista_id, list(dict.fromkeys(dados.ajudantes))
    e.endereco = dados.endereco.model_dump()
    e.contato_nome, e.contato_telefone = dados.contato_nome.strip(), dados.contato_telefone.strip()
    e.levar, e.itens, e.peso_kg = dados.levar.model_dump(), itens, peso
    e.area_m2 = round(sum(p.area_m2 for p in projetos), 2)
    e.observacoes = dados.observacoes.strip()


@router.post("/entregas")
def criar_entrega(dados: EntregaEntrada, sessao: Sessao = Depends(editar), db: Session = Depends(get_db)):
    travar_empresa(db, sessao.empresa_id)
    _validar_equipe(db, sessao, dados)
    projetos = _carregar_projetos(db, sessao, dados.projetos)
    itens, peso = _carga(db, sessao, projetos, dados.levar)
    for _tentativa in range(3):
        numero = (db.query(func.max(Entrega.numero)).filter(Entrega.empresa_id == sessao.empresa_id)
                  .scalar() or 0) + 1
        e = Entrega(empresa_id=sessao.empresa_id, numero=numero, status="programada", criado_por_id=sessao.usuario.id,
                    criado_em=agora(), status_em=agora(), recebido_por="")
        _aplicar(e, dados, itens, peso, projetos)
        db.add(e)
        try:
            db.flush()
            db.add_all(EntregaProjeto(entrega_id=e.id, projeto_id=p.id) for p in projetos)
            quando = f"{e.data:%d/%m/%Y}"
            registrar(db, sessao, "entrega", e.id, "programou",
                      f"Programou a entrega E-{numero:04d} para {quando} ({', '.join(f'P-{p.numero:04d}' for p in projetos)})",
                      {"data": e.data.isoformat(), "projetos": [p.id for p in projetos]})
            for p in projetos:
                registrar(db, sessao, "projeto", p.id, "programou_entrega", f"Entrou na entrega E-{numero:04d} de {quando}",
                          {"entrega_id": e.id})
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        avisos = _avisos(db, sessao, peso, e.data, e.periodo, e.veiculo_id, e.motorista_id, e.id)
        return {**_resumo(db, e, projetos), "itens": e.itens, "avisos": avisos}
    raise HTTPException(409, "Não foi possível numerar a entrega. Tente salvar de novo.")


@router.put("/entregas/{entrega_id}")
def atualizar_entrega(entrega_id: int, dados: EntregaEntrada, sessao: Sessao = Depends(editar),
                      db: Session = Depends(get_db)):
    travar_empresa(db, sessao.empresa_id)
    e = _entrega(db, sessao, entrega_id)
    if e.status != "programada":
        raise HTTPException(409, "Só dá para editar uma entrega programada.")
    _validar_equipe(db, sessao, dados)
    projetos = _carregar_projetos(db, sessao, dados.projetos, entrega_id=e.id)
    itens, peso = _carga(db, sessao, projetos, dados.levar)
    data_antes = e.data
    _aplicar(e, dados, itens, peso, projetos)
    texto = f"Reprogramou a entrega: {data_antes:%d/%m/%Y} → {e.data:%d/%m/%Y}" if e.data != data_antes else "Editou a entrega"
    registrar(db, sessao, "entrega", e.id, "editou", texto, {"data": e.data.isoformat()})
    db.query(EntregaProjeto).filter(EntregaProjeto.entrega_id == e.id).delete()
    db.add_all(EntregaProjeto(entrega_id=e.id, projeto_id=p.id) for p in projetos)
    db.commit()
    avisos = _avisos(db, sessao, peso, e.data, e.periodo, e.veiculo_id, e.motorista_id, e.id)
    return {**_resumo(db, e, projetos), "itens": e.itens, "avisos": avisos}


class NovoStatus(BaseModel):
    status: StatusEntrega
    recebido_por: str = Field(default="", max_length=160)


@router.patch("/entregas/{entrega_id}/status")
def mudar_status(entrega_id: int, dados: NovoStatus, sessao: Sessao = Depends(editar), db: Session = Depends(get_db)):
    e = _entrega(db, sessao, entrega_id)
    if dados.status == e.status:
        return _resumo(db, e)
    if dados.status not in TRANSICOES[e.status]:
        raise HTTPException(409, "Essa mudança de situação não é permitida para esta entrega.")
    projetos = _projetos_da_entrega(db, e)
    if dados.status == "entregue":
        e.entregue_em = agora()
        e.recebido_por = dados.recebido_por.strip()
        for p in projetos:  # a OF termina aqui
            p.status, p.status_em = "entregue", agora()
    elif e.status == "entregue":
        e.entregue_em = None
        e.recebido_por = ""
        for p in projetos:
            p.status, p.status_em = "produzido", agora()
    texto = f"Mudou a situação: {STATUS_ENTREGA[e.status]} → {STATUS_ENTREGA[dados.status]}"
    if dados.status == "entregue" and e.recebido_por:
        texto += f" (recebido por {e.recebido_por})"
    registrar(db, sessao, "entrega", e.id, "situacao", texto, {"de": e.status, "para": dados.status})
    if dados.status in ("entregue", "cancelada"):
        for p in projetos:
            registrar(db, sessao, "projeto", p.id, "entrega",
                      f"{'Entregue' if dados.status == 'entregue' else 'Saiu da entrega cancelada'} E-{e.numero:04d}",
                      {"entrega_id": e.id})
    e.status, e.status_em = dados.status, agora()
    db.commit()
    return _resumo(db, e, projetos)
