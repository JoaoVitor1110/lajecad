"""Regras de usuários compartilhadas entre a área da fábrica e a área do administrador."""

from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .auth import LIMITE_USUARIOS, PAPEIS, novo_token_link
from .config import CONVITE_DIAS, REDEFINICAO_HORAS
from .models import Empresa, TokenSenha, Usuario


def criar_link(db: Session, usuario: Usuario, tipo: str) -> str:
    """Gera um link de uso único (convite ou redefinição) e invalida os anteriores do usuário. Não faz commit."""
    agora = datetime.now(timezone.utc)
    for antigo in db.query(TokenSenha).filter(TokenSenha.usuario_id == usuario.id, TokenSenha.usado_em.is_(None)):
        antigo.usado_em = agora
    token, token_hash = novo_token_link()
    validade = timedelta(days=CONVITE_DIAS) if tipo == "convite" else timedelta(hours=REDEFINICAO_HORAS)
    db.add(TokenSenha(usuario_id=usuario.id, token_hash=token_hash, tipo=tipo, expira_em=agora + validade))
    return token


def usuarios_ativos(db: Session, empresa_id: int) -> int:
    return db.query(Usuario).filter(Usuario.empresa_id == empresa_id, Usuario.ativo.is_(True),
                                    Usuario.superadmin.is_(False)).count()


def checar_limite(db: Session, empresa: Empresa) -> None:
    limite = LIMITE_USUARIOS.get(empresa.plano)
    if limite is not None and usuarios_ativos(db, empresa.id) >= limite:
        raise HTTPException(409, f"O plano {empresa.plano} permite até {limite} usuários ativos. "
                                 "Desative alguém ou mude de plano.")


def convidar(db: Session, empresa: Empresa, nome: str, email: str, papel: str) -> tuple[Usuario, str]:
    """Cria o usuário sem senha e devolve o link de convite. Não faz commit."""
    email = email.strip().lower()
    if "@" not in email:
        raise HTTPException(422, "Informe um e-mail válido.")
    if papel not in PAPEIS:
        raise HTTPException(422, "Papel inválido.")
    if db.query(Usuario).filter(Usuario.email == email).first():
        raise HTTPException(409, "Este e-mail já tem acesso ao LajeCAD.")
    checar_limite(db, empresa)
    u = Usuario(empresa_id=empresa.id, nome=nome.strip() or email, email=email, papel=papel, ativo=True)
    db.add(u)
    db.flush()
    return u, criar_link(db, u, "convite")


def resumo_usuario(u: Usuario) -> dict:
    return {
        "id": u.id, "nome": u.nome, "email": u.email, "papel": u.papel, "ativo": u.ativo,
        "pendente": u.senha_hash is None,
        "ultimo_acesso": u.ultimo_acesso.isoformat() if u.ultimo_acesso else None,
        "criado_em": u.criado_em.isoformat(),
    }
