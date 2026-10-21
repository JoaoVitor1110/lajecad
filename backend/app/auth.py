from datetime import datetime, timedelta, timezone
import hmac

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import ADMIN_EMAIL, ADMIN_PASSWORD, SECRET_KEY, TOKEN_HOURS

_bearer = HTTPBearer(auto_error=False)


def autenticar(email: str, senha: str) -> bool:
    return (hmac.compare_digest(email.strip().lower(), ADMIN_EMAIL.lower())
            and hmac.compare_digest(senha, ADMIN_PASSWORD))


def criar_token(email: str) -> str:
    expira = datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)
    return jwt.encode({"sub": email, "exp": expira}, SECRET_KEY, algorithm="HS256")


def usuario_atual(cred: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    if cred is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Faça login para continuar.")
    try:
        dados = jwt.decode(cred.credentials, SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sessão expirada. Entre novamente.")
    return dados["sub"]
