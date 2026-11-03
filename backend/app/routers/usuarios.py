from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import LIMITE_USUARIOS, Sessao, exigir
from ..contas import checar_limite, convidar, criar_link, resumo_usuario, usuarios_ativos
from ..email import enviar_link, link_senha as montar_link
from ..historico import registrar
from ..db import get_db
from ..models import Empresa, Usuario

router = APIRouter(prefix="/api/usuarios", tags=["usuarios"])

Papel = Literal["dono", "gerente", "vendedor", "visualizador"]
gerenciar = exigir("usuarios.gerenciar")


def _usuario_da_empresa(db: Session, sessao: Sessao, usuario_id: int) -> Usuario:
    u = db.get(Usuario, usuario_id)
    if u is None or u.empresa_id != sessao.empresa_id or u.superadmin:
        raise HTTPException(404, "Usuário não encontrado.")
    return u


@router.get("")
def listar(sessao: Sessao = Depends(gerenciar), db: Session = Depends(get_db)):
    empresa = db.get(Empresa, sessao.empresa_id)
    usuarios = (db.query(Usuario)
                .filter(Usuario.empresa_id == sessao.empresa_id, Usuario.superadmin.is_(False))
                .order_by(Usuario.ativo.desc(), Usuario.nome))
    return {
        "usuarios": [resumo_usuario(u) for u in usuarios],
        "plano": empresa.plano,
        "limite": LIMITE_USUARIOS.get(empresa.plano),
        "ativos": usuarios_ativos(db, empresa.id),
    }


class Convite(BaseModel):
    nome: str = Field(default="", max_length=160)
    email: str = Field(min_length=3, max_length=254)
    papel: Papel = "vendedor"


@router.post("/convites")
def criar_convite(dados: Convite, request: Request, sessao: Sessao = Depends(gerenciar), db: Session = Depends(get_db)):
    empresa = db.get(Empresa, sessao.empresa_id)
    u, token = convidar(db, empresa, dados.nome, dados.email, dados.papel)
    registrar(db, sessao, "usuario", u.id, "convidou", f"Convidou {u.nome} ({u.email}) como {u.papel}")
    db.commit()
    enviado = enviar_link(u.nome, u.email, "convite", montar_link(str(request.base_url), token), empresa.nome)
    return {"usuario": resumo_usuario(u), "token": token, "email_enviado": enviado}


class Alteracao(BaseModel):
    papel: Papel | None = None
    ativo: bool | None = None


def _donos_ativos(db: Session, empresa_id: int, exceto: int) -> int:
    return db.query(Usuario).filter(Usuario.empresa_id == empresa_id, Usuario.papel == "dono",
                                    Usuario.ativo.is_(True), Usuario.id != exceto).count()


@router.patch("/{usuario_id}")
def alterar(usuario_id: int, dados: Alteracao, sessao: Sessao = Depends(gerenciar), db: Session = Depends(get_db)):
    u = _usuario_da_empresa(db, sessao, usuario_id)
    deixa_de_ser_dono = (dados.papel is not None and dados.papel != "dono") or dados.ativo is False
    if u.papel == "dono" and deixa_de_ser_dono and _donos_ativos(db, u.empresa_id, u.id) == 0:
        raise HTTPException(409, "A fábrica precisa de pelo menos um dono ativo.")
    if u.id == sessao.usuario.id and dados.ativo is False:
        raise HTTPException(409, "Você não pode desativar o próprio usuário.")
    if dados.ativo is True and not u.ativo:
        checar_limite(db, db.get(Empresa, u.empresa_id))
    if dados.papel is not None and dados.papel != u.papel:
        registrar(db, sessao, "usuario", u.id, "papel", f"Mudou o papel de {u.nome}: {u.papel} → {dados.papel}",
                  {"de": u.papel, "para": dados.papel})
        u.papel = dados.papel
    if dados.ativo is not None and dados.ativo != u.ativo:
        registrar(db, sessao, "usuario", u.id, "ativo", f"{'Reativou' if dados.ativo else 'Desativou'} {u.nome}")
        u.ativo = dados.ativo
        if not dados.ativo:
            u.token_versao += 1  # derruba a sessão aberta
    db.commit()
    return resumo_usuario(u)


@router.post("/{usuario_id}/link-senha")
def link_senha(usuario_id: int, request: Request, sessao: Sessao = Depends(gerenciar), db: Session = Depends(get_db)):
    """Novo link para o usuário definir a senha (convite reenviado ou senha esquecida)."""
    u = _usuario_da_empresa(db, sessao, usuario_id)
    if not u.ativo:
        raise HTTPException(409, "Ative o usuário antes de gerar um link.")
    tipo = "convite" if u.senha_hash is None else "redefinicao"
    token = criar_link(db, u, tipo)
    db.commit()
    empresa = db.get(Empresa, sessao.empresa_id)
    enviado = enviar_link(u.nome, u.email, tipo, montar_link(str(request.base_url), token), empresa.nome)
    return {"token": token, "email_enviado": enviado}
