from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from ..auth import autenticar, criar_token

router = APIRouter(prefix="/api/auth", tags=["auth"])


class Login(BaseModel):
    email: str
    senha: str


@router.post("/login")
def login(dados: Login):
    if not autenticar(dados.email, dados.senha):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.")
    return {"token": criar_token(dados.email), "email": dados.email}
