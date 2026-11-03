import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config, email, models  # noqa: F401  (models registra as tabelas)
from .backup import iniciar_agendador
from .config import APP_NAME, BACKUP_AUTOMATICO, MODO_DESENVOLVIMENTO, STATIC_DIR, problemas_de_seguranca
from .db import SessionLocal
from .migracoes import migrar
from .routers import (admin, assinatura, auth, cadastros, clientes, empresa, historico, logistica, orcamentos, painel, projeto,
                      projetos, usuarios)
from .seed import garantir_superadmin


@asynccontextmanager
async def lifespan(_app: FastAPI):
    problemas = problemas_de_seguranca()
    if problemas and not MODO_DESENVOLVIMENTO:
        # melhor não subir do que subir com uma chave que está publicada no GitHub
        raise RuntimeError("Configuração insegura para produção. Ajuste as variáveis de ambiente:\n- "
                           + "\n- ".join(problemas))
    if email.ativo() and not config.APP_URL:
        logging.getLogger("lajecad").warning("SMTP configurado sem APP_URL: o \"esqueci minha senha\" fica desligado "
                                             "até APP_URL ter o endereço público do sistema.")
    migrar()
    with SessionLocal() as db:
        garantir_superadmin(db)
    if BACKUP_AUTOMATICO:
        iniciar_agendador()
    yield


app = FastAPI(title=APP_NAME, lifespan=lifespan)

app.include_router(auth.router)
app.include_router(projeto.router)
app.include_router(cadastros.router)
app.include_router(orcamentos.router)
app.include_router(usuarios.router)
app.include_router(admin.router)
app.include_router(painel.router)
app.include_router(projetos.router)
app.include_router(empresa.router)
app.include_router(logistica.router)
app.include_router(clientes.router)
app.include_router(historico.router)
app.include_router(assinatura.router)


@app.get("/api/saude")
def saude():
    return {"ok": True, "app": APP_NAME}


# Frontend React compilado (pasta static). Qualquer rota fora de /api devolve o index.html.
if (STATIC_DIR / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")

    @app.get("/{caminho:path}", include_in_schema=False)
    def spa(caminho: str):
        if caminho.startswith("api/"):
            return JSONResponse({"detail": "Rota não encontrada."}, status_code=404)
        arquivo = STATIC_DIR / caminho
        if caminho and arquivo.is_file() and STATIC_DIR in arquivo.resolve().parents:
            return FileResponse(arquivo)
        return FileResponse(STATIC_DIR / "index.html")
