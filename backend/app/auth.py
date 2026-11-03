"""Senhas, sessões e permissões.

Todo acesso a dados de negócio passa por `Sessao.empresa_id`, que vem do usuário logado
(ou da empresa que o super administrador está acessando), nunca de um parâmetro da requisição.
"""

from __future__ import annotations

import hashlib
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import SECRET_KEY, TOKEN_HOURS
from .db import get_db
from .models import Empresa, Usuario

# --- senhas -------------------------------------------------------------------

_hasher = PasswordHasher()  # Argon2id
SENHA_MINIMA = 8


def gerar_hash(senha: str) -> str:
    return _hasher.hash(senha)


def conferir_senha(senha_hash: str | None, senha: str) -> bool:
    if not senha_hash:
        return False
    try:
        return _hasher.verify(senha_hash, senha)
    except (VerificationError, InvalidHashError):
        return False


def validar_senha_nova(senha: str) -> None:
    if len(senha) < SENHA_MINIMA:
        raise HTTPException(422, f"A senha precisa ter pelo menos {SENHA_MINIMA} caracteres.")


# --- links de convite e redefinição ---------------------------------------------

def novo_token_link() -> tuple[str, str]:
    """Devolve (token para o link, hash para guardar no banco)."""
    token = secrets.token_urlsafe(32)
    return token, hash_token_link(token)


def hash_token_link(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# --- papéis ---------------------------------------------------------------------

PAPEIS = ("dono", "gerente", "vendedor", "visualizador")

PERMISSOES: dict[str, set[str]] = {
    "dono": {"orcamentos.editar", "projetos.emitir", "logistica.editar", "precos.editar", "config.editar",
             "usuarios.gerenciar", "assinatura.gerenciar"},
    "gerente": {"orcamentos.editar", "projetos.emitir", "logistica.editar", "precos.editar", "config.editar"},
    "vendedor": {"orcamentos.editar"},
    "visualizador": set(),
}

LIMITE_USUARIOS = {"basico": 2, "profissional": 5, "fabrica": None}  # None = sem limite
LIMITE_PROJETOS_MES = {"basico": 20, "profissional": 80, "fabrica": None}

# --- sessão ---------------------------------------------------------------------

_bearer = HTTPBearer(auto_error=False)


def criar_token(usuario: Usuario, empresa_id: int | None = None) -> str:
    """empresa_id só é usado pelo super administrador para entrar em uma fábrica."""
    dados = {
        "sub": str(usuario.id),
        "v": usuario.token_versao,
        "exp": datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS),
    }
    if empresa_id is not None:
        dados["emp"] = empresa_id
    return jwt.encode(dados, SECRET_KEY, algorithm="HS256")


@dataclass
class Sessao:
    usuario: Usuario
    empresa_id: int | None
    papel: str
    permissoes: set[str] = field(default_factory=set)
    empresa: Empresa | None = None

    @property
    def superadmin(self) -> bool:
        return self.usuario.superadmin

    def pode(self, permissao: str) -> bool:
        return permissao in self.permissoes


def _negar(mensagem: str = "Sessão expirada. Entre novamente.") -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, mensagem)


def sessao_atual(cred: HTTPAuthorizationCredentials | None = Depends(_bearer),
                 db: Session = Depends(get_db)) -> Sessao:
    if cred is None:
        raise _negar("Faça login para continuar.")
    try:
        dados = jwt.decode(cred.credentials, SECRET_KEY, algorithms=["HS256"])
        usuario = db.get(Usuario, int(dados["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise _negar()
    if usuario is None or not usuario.ativo or dados.get("v") != usuario.token_versao:
        raise _negar()

    if usuario.superadmin:
        empresa_id = dados.get("emp")
        papel = "dono" if empresa_id else "superadmin"
        empresa = db.get(Empresa, empresa_id) if empresa_id else None
    else:
        empresa_id = usuario.empresa_id
        papel = usuario.papel
        empresa = db.get(Empresa, empresa_id) if empresa_id else None
        if empresa is None or not empresa.ativa:
            raise _negar("O acesso desta fábrica está suspenso. Fale com o suporte do LajeCAD.")

    return Sessao(usuario=usuario, empresa_id=empresa_id, papel=papel, permissoes=set(PERMISSOES.get(papel, set())),
                  empresa=empresa)


def sessao_empresa(sessao: Sessao = Depends(sessao_atual)) -> Sessao:
    """Exige que a sessão esteja dentro de uma fábrica."""
    if sessao.empresa_id is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Escolha uma fábrica em Empresas para acessar estes dados.")
    return sessao


def exigir(permissao: str, mesmo_bloqueada: bool = False):
    """Permissão para alterar. Fábrica com assinatura vencida fica só leitura (402), menos nas rotas de pagar
    (`mesmo_bloqueada`) e para o suporte do LajeCAD."""

    def verificar(sessao: Sessao = Depends(sessao_empresa)) -> Sessao:
        if not sessao.pode(permissao):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Seu usuário não tem permissão para esta ação.")
        if not mesmo_bloqueada and not sessao.superadmin and sessao.empresa is not None:
            from .assinatura import situacao  # evita import circular (assinatura -> models)

            s = situacao(sessao.empresa)
            if not s["liberada"]:
                raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, s["aviso"])
        return sessao

    return verificar


def exigir_superadmin(sessao: Sessao = Depends(sessao_atual)) -> Sessao:
    if not sessao.superadmin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Área restrita ao administrador do LajeCAD.")
    return sessao


# --- proteção contra tentativas repetidas de login --------------------------------

class LimiteLogin:
    """Bloqueia o e-mail por alguns minutos depois de muitas senhas erradas seguidas (por processo)."""

    def __init__(self, tentativas: int = 8, janela_s: int = 900, bloqueio_s: int = 900):
        self.tentativas, self.janela_s, self.bloqueio_s = tentativas, janela_s, bloqueio_s
        self._falhas: dict[str, list[float]] = {}
        self._bloqueado_ate: dict[str, float] = {}
        self._trava = threading.Lock()

    def bloqueado(self, chave: str) -> int:
        """Segundos restantes de bloqueio (0 se liberado)."""
        with self._trava:
            return max(0, int(self._bloqueado_ate.get(chave, 0) - time.time()))

    def falhou(self, chave: str) -> None:
        agora = time.time()
        with self._trava:
            recentes = [t for t in self._falhas.get(chave, []) if agora - t < self.janela_s] + [agora]
            self._falhas[chave] = recentes
            if len(recentes) >= self.tentativas:
                self._bloqueado_ate[chave] = agora + self.bloqueio_s
                self._falhas.pop(chave, None)

    def sucesso(self, chave: str) -> None:
        with self._trava:
            self._falhas.pop(chave, None)
            self._bloqueado_ate.pop(chave, None)


limite_login = LimiteLogin()  # por e-mail + IP: quem erra a senha não tranca o colega do mesmo e-mail em outro lugar
# por e-mail, de qualquer IP: o IP atrás do proxy vem do X-Forwarded-For, que quem ataca pode trocar à vontade
limite_login_email = LimiteLogin(tentativas=20)


class LimitePedidos:
    """No máximo `maximo` pedidos por chave na janela (por processo). Para o "esqueci minha senha"."""

    def __init__(self, maximo: int, janela_s: int):
        self.maximo, self.janela_s = maximo, janela_s
        self._pedidos: dict[str, list[float]] = {}
        self._trava = threading.Lock()

    def permite(self, chave: str) -> bool:
        agora = time.time()
        with self._trava:
            recentes = [t for t in self._pedidos.get(chave, []) if agora - t < self.janela_s]
            if len(recentes) >= self.maximo:
                self._pedidos[chave] = recentes
                return False
            self._pedidos[chave] = recentes + [agora]
            return True


limite_esqueci_email = LimitePedidos(3, 3600)  # 3 por e-mail por hora
limite_esqueci_ip = LimitePedidos(20, 3600)  # 20 por endereço por hora
