from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import config, email
from ..auth import (PERMISSOES, Sessao, conferir_senha, criar_token, gerar_hash, hash_token_link, limite_esqueci_email,
                    limite_esqueci_ip, limite_login, limite_login_email, sessao_atual, validar_senha_nova)
from ..contas import criar_link
from ..config import APP_NAME, PERMITIR_CADASTRO
from ..db import get_db
from ..assinatura import situacao
from ..models import Empresa, TokenSenha, Usuario
from ..seed import provisionar_empresa

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _utc(d: datetime) -> datetime:
    # SQLite devolve datas sem fuso; o banco grava sempre em UTC
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def perfil(sessao_ou_usuario, db: Session, empresa_id: int | None = None) -> dict:
    """Dados do usuário logado para as telas: quem é, em qual fábrica está e o que pode fazer."""
    if isinstance(sessao_ou_usuario, Sessao):
        u, empresa_id, papel, permissoes = (sessao_ou_usuario.usuario, sessao_ou_usuario.empresa_id,
                                            sessao_ou_usuario.papel, sessao_ou_usuario.permissoes)
    else:
        u = sessao_ou_usuario
        empresa_id = empresa_id if u.superadmin else u.empresa_id
        papel = ("dono" if empresa_id else "superadmin") if u.superadmin else u.papel
        permissoes = PERMISSOES.get(papel, set())
    empresa = db.get(Empresa, empresa_id) if empresa_id else None
    return {
        "usuario": {"id": u.id, "nome": u.nome, "email": u.email, "papel": papel, "superadmin": u.superadmin},
        "empresa": {"id": empresa.id, "nome": empresa.nome, "plano": empresa.plano,
                    "assinatura": situacao(empresa)} if empresa else None,
        "permissoes": sorted(permissoes),
    }


@router.get("/publico")
def publico():
    return {"app": APP_NAME, "permite_cadastro": PERMITIR_CADASTRO, "email": email.esqueci_disponivel()}


class Esqueci(BaseModel):
    email: str = Field(min_length=3, max_length=254)


@router.post("/esqueci-senha")
def esqueci_senha(dados: Esqueci, request: Request, envios: BackgroundTasks, db: Session = Depends(get_db)):
    """Manda o link de nova senha por e-mail. A resposta é sempre a mesma: não revela quais e-mails têm cadastro."""
    resposta = {"ok": True, "email_disponivel": email.esqueci_disponivel()}
    endereco = dados.email.strip().lower()
    ip = request.client.host if request.client else "?"
    if not email.esqueci_disponivel() or not limite_esqueci_ip.permite(ip) or not limite_esqueci_email.permite(endereco):
        return resposta
    u = db.query(Usuario).filter(Usuario.email == endereco).one_or_none()
    empresa = db.get(Empresa, u.empresa_id) if u and u.empresa_id else None
    if u is None or not u.ativo or (empresa is not None and not empresa.ativa):
        return resposta
    tipo = "convite" if u.senha_hash is None else "redefinicao"
    token = criar_link(db, u, tipo)
    db.commit()
    # depois da resposta: o tempo do SMTP não pode revelar que o e-mail tem cadastro
    envios.add_task(email.enviar_link, u.nome, u.email, tipo, f"{config.APP_URL}/definir-senha?token={token}",
                    empresa.nome if empresa else None)
    return resposta


class Login(BaseModel):
    email: str
    senha: str


_HASH_FALSO = gerar_hash("senha-que-ninguem-tem")


@router.post("/login")
def login(dados: Login, request: Request, db: Session = Depends(get_db)):
    email = dados.email.strip().lower()
    chave = f"{email}|{request.client.host if request.client else ''}"
    espera = max(limite_login.bloqueado(chave), limite_login_email.bloqueado(email))
    if espera:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            f"Muitas tentativas. Tente de novo em {max(1, espera // 60)} minuto(s).")

    u = db.query(Usuario).filter(Usuario.email == email).one_or_none()
    if u is not None and u.senha_hash is None and u.ativo:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Conclua o cadastro pelo link de convite que você recebeu.")
    if u is None:
        conferir_senha(_HASH_FALSO, dados.senha)  # mesmo tempo de resposta com e sem cadastro
    if u is None or not u.ativo or not conferir_senha(u.senha_hash, dados.senha):
        limite_login.falhou(chave)
        limite_login_email.falhou(email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.")
    if not u.superadmin:
        empresa = db.get(Empresa, u.empresa_id)
        if empresa is None or not empresa.ativa:
            raise HTTPException(status.HTTP_403_FORBIDDEN,
                                "O acesso desta fábrica está suspenso. Fale com o suporte do LajeCAD.")

    limite_login.sucesso(chave)
    limite_login_email.sucesso(email)
    u.ultimo_acesso = _agora()
    db.commit()
    return {"token": criar_token(u), **perfil(u, db)}


@router.get("/eu")
def eu(sessao: Sessao = Depends(sessao_atual), db: Session = Depends(get_db)):
    return perfil(sessao, db)


class MeusDados(BaseModel):
    nome: str = Field(min_length=1, max_length=160)


@router.put("/eu")
def atualizar_eu(dados: MeusDados, sessao: Sessao = Depends(sessao_atual), db: Session = Depends(get_db)):
    sessao.usuario.nome = dados.nome.strip()
    db.commit()
    return perfil(sessao, db)


class TrocaSenha(BaseModel):
    senha_atual: str
    nova: str


@router.post("/senha")
def trocar_senha(dados: TrocaSenha, sessao: Sessao = Depends(sessao_atual), db: Session = Depends(get_db)):
    u = sessao.usuario
    if not conferir_senha(u.senha_hash, dados.senha_atual):
        raise HTTPException(422, "A senha atual está incorreta.")
    validar_senha_nova(dados.nova)
    u.senha_hash = gerar_hash(dados.nova)
    u.token_versao += 1  # encerra as outras sessões abertas
    db.commit()
    return {"token": criar_token(u, sessao.empresa_id if u.superadmin else None)}


def _token_valido(db: Session, token: str) -> TokenSenha:
    t = db.query(TokenSenha).filter(TokenSenha.token_hash == hash_token_link(token)).one_or_none()
    if t is None or t.usado_em is not None or _utc(t.expira_em) < _agora():
        raise HTTPException(404, "Este link é inválido ou expirou. Peça um novo link ao responsável pela fábrica.")
    return t


@router.get("/link/{token}")
def ver_link(token: str, db: Session = Depends(get_db)):
    t = _token_valido(db, token)
    u = db.get(Usuario, t.usuario_id)
    empresa = db.get(Empresa, u.empresa_id) if u.empresa_id else None
    return {"tipo": t.tipo, "nome": u.nome, "email": u.email, "empresa": empresa.nome if empresa else None}


class DefinirSenha(BaseModel):
    token: str
    senha: str
    nome: str | None = None


@router.post("/definir-senha")
def definir_senha(dados: DefinirSenha, db: Session = Depends(get_db)):
    t = _token_valido(db, dados.token)
    validar_senha_nova(dados.senha)
    u = db.get(Usuario, t.usuario_id)
    if not u.ativo:
        raise HTTPException(403, "Este usuário foi desativado.")
    # marca como usado só se ninguém marcou antes: dois envios juntos do mesmo link passavam os dois pela conferência
    marcados = (db.query(TokenSenha).filter(TokenSenha.id == t.id, TokenSenha.usado_em.is_(None))
                .update({TokenSenha.usado_em: _agora()}, synchronize_session=False))
    if marcados == 0:
        db.rollback()
        raise HTTPException(404, "Este link já foi usado. Entre com a senha definida ou peça um novo link.")
    if dados.nome and dados.nome.strip():
        u.nome = dados.nome.strip()
    u.senha_hash = gerar_hash(dados.senha)
    u.token_versao += 1
    u.ultimo_acesso = _agora()
    db.commit()
    return {"token": criar_token(u), **perfil(u, db)}


class Cadastro(BaseModel):
    empresa: str = Field(min_length=2, max_length=160)
    cnpj: str = ""
    nome: str = Field(min_length=1, max_length=160)
    email: str = Field(min_length=5, max_length=254)
    senha: str


@router.post("/cadastro")
def cadastro(dados: Cadastro, db: Session = Depends(get_db)):
    if not PERMITIR_CADASTRO:
        raise HTTPException(403, "O cadastro está fechado. Fale com a equipe do LajeCAD para criar sua conta.")
    email = dados.email.strip().lower()
    if "@" not in email:
        raise HTTPException(422, "Informe um e-mail válido.")
    if db.query(Usuario).filter(Usuario.email == email).first():
        raise HTTPException(409, "Este e-mail já tem acesso ao LajeCAD. Use a tela de login.")
    validar_senha_nova(dados.senha)
    empresa = provisionar_empresa(db, dados.empresa, dados.cnpj, "basico")
    u = Usuario(empresa_id=empresa.id, nome=dados.nome.strip(), email=email, senha_hash=gerar_hash(dados.senha),
                papel="dono", ativo=True, ultimo_acesso=_agora())
    db.add(u)
    db.commit()
    return {"token": criar_token(u), **perfil(u, db)}
