"""Logo da fábrica: enviado em Configurações e impresso na proposta e no projeto."""

import hashlib

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from ..auth import Sessao, exigir
from ..historico import registrar
from ..db import get_db
from ..uploads import ler_ate
from ..models import Empresa

router = APIRouter(tags=["empresa"])

LOGO_MAX_KB = 500
# só imagens raster: SVG pode carregar script
ASSINATURAS = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg"}


def _tipo_imagem(conteudo: bytes) -> str | None:
    for assinatura, tipo in ASSINATURAS.items():
        if conteudo.startswith(assinatura):
            return tipo
    if conteudo[:4] == b"RIFF" and conteudo[8:12] == b"WEBP":
        return "image/webp"
    return None


def logo_url(empresa: Empresa | None) -> str | None:
    """Endereço público do logo. O hash no caminho muda a cada troca, o que permite cache longo."""
    if empresa is None or not empresa.logo_hash:
        return None
    return f"/api/logos/{empresa.id}/{empresa.logo_hash}"


@router.post("/api/empresa/logo")
async def enviar_logo(arquivo: UploadFile = File(...), sessao: Sessao = Depends(exigir("config.editar")),
                      db: Session = Depends(get_db)):
    conteudo = await ler_ate(arquivo, LOGO_MAX_KB * 1024,
                             f"O logo precisa ter até {LOGO_MAX_KB} KB. Reduza a imagem e envie de novo.")
    tipo = _tipo_imagem(conteudo)
    if tipo is None:
        raise HTTPException(415, "Envie o logo em PNG, JPG ou WEBP.")
    empresa = db.get(Empresa, sessao.empresa_id)
    empresa.logo, empresa.logo_tipo = conteudo, tipo
    empresa.logo_hash = hashlib.sha256(conteudo).hexdigest()[:24]
    registrar(db, sessao, "configuracao", None, "logo", "Trocou o logo da fábrica")
    db.commit()
    return {"logo_url": logo_url(empresa)}


@router.delete("/api/empresa/logo")
def remover_logo(sessao: Sessao = Depends(exigir("config.editar")), db: Session = Depends(get_db)):
    empresa = db.get(Empresa, sessao.empresa_id)
    empresa.logo = empresa.logo_tipo = empresa.logo_hash = None
    registrar(db, sessao, "configuracao", None, "logo", "Removeu o logo da fábrica")
    db.commit()
    return {"logo_url": None}


@router.get("/api/logos/{empresa_id}/{hash_logo}", include_in_schema=False)
def ver_logo(empresa_id: int, hash_logo: str, db: Session = Depends(get_db)):
    empresa = db.get(Empresa, empresa_id)
    if empresa is None or not empresa.logo or empresa.logo_hash != hash_logo:
        raise HTTPException(404, "Logo não encontrado.")
    return Response(empresa.logo, media_type=empresa.logo_tipo,
                    headers={"Cache-Control": "public, max-age=31536000, immutable",
                             "X-Content-Type-Options": "nosniff"})
