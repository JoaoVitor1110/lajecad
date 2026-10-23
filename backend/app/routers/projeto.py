from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ..auth import Sessao, sessao_empresa
from ..config import MAX_UPLOAD_MB, SAMPLES_DIR
from ..db import get_db
from ..dwg import MENSAGEM_DXF, ErroDWG, disponivel as dwg_disponivel, dwg_para_dxf
from ..dxf_import import ErroDXF, importar_dxf
from ..models import Configuracao, SistemaLaje
from ..paginacao import paginar_painel, resumo_vigotas

router = APIRouter(prefix="/api/projeto", tags=["projeto"], dependencies=[Depends(sessao_empresa)])

EXEMPLO = SAMPLES_DIR / "casa_exemplo.dxf"


def _ler_planta(conteudo: bytes, dwg: bool, unidade: str | None) -> dict:
    return importar_dxf(dwg_para_dxf(conteudo) if dwg else conteudo, unidade)


@router.post("/importar")
async def importar(arquivo: UploadFile = File(...), unidade: str = Form("auto")):
    nome = (arquivo.filename or "").lower()
    dwg = nome.endswith(".dwg")
    if not (dwg or nome.endswith(".dxf")):
        raise HTTPException(415, "Envie a planta em .dwg ou .dxf.")
    if dwg and not dwg_disponivel():
        raise HTTPException(415, f"Este servidor ainda não lê DWG. {MENSAGEM_DXF}")
    conteudo = await arquivo.read()
    if len(conteudo) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"Arquivo maior que {MAX_UPLOAD_MB} MB.")
    try:
        # conversão e leitura levam segundos de CPU: fora do laço de eventos, para não travar os outros usuários
        return await run_in_threadpool(_ler_planta, conteudo, dwg, None if unidade == "auto" else unidade)
    except (ErroDXF, ErroDWG) as exc:
        raise HTTPException(422, str(exc))


@router.get("/exemplo")
def exemplo():
    return importar_dxf(EXEMPLO.read_bytes(), "m")


@router.get("/exemplo.dxf")
def exemplo_arquivo():
    return FileResponse(EXEMPLO, filename="casa_exemplo.dxf", media_type="application/dxf")


class PainelEntrada(BaseModel):
    id: str
    nome: str
    pontos: list[list[float]]
    sistema_id: int
    direcao: Literal["auto", "x", "y"] = "auto"


class PaginacaoEntrada(BaseModel):
    paineis: list[PainelEntrada]


@router.post("/paginar")
def paginar(dados: PaginacaoEntrada, sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    calculo = db.query(Configuracao).filter(Configuracao.empresa_id == sessao.empresa_id).one().dados["calculo"]
    sistemas = {s.id: s for s in db.query(SistemaLaje).filter(SistemaLaje.empresa_id == sessao.empresa_id)}
    saida = []
    for painel in dados.paineis:
        sistema = sistemas.get(painel.sistema_id)
        if sistema is None:
            raise HTTPException(422, f"Sistema de laje {painel.sistema_id} não existe.")
        if len(painel.pontos) < 3:
            raise HTTPException(422, f"O painel {painel.nome} precisa de pelo menos 3 pontos.")
        resultado = paginar_painel(painel.pontos, _sistema_dict(sistema), calculo, painel.direcao)
        saida.append({**painel.model_dump(), "resultado": resultado})
    return {"paineis": saida, "producao": resumo_vigotas(saida)}


def _sistema_dict(s: SistemaLaje) -> dict:
    return {c.name: getattr(s, c.name) for c in SistemaLaje.__table__.columns}
