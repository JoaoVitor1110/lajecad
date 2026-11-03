import asyncio
import os
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ..auth import Sessao, sessao_empresa
from ..config import MAX_UPLOAD_MB, SAMPLES_DIR
from ..db import get_db
from ..dwg import MENSAGEM_DXF, ErroDWG, disponivel as dwg_disponivel, dwg_para_dxf
from ..uploads import ler_ate
from ..dxf_import import ErroDXF, importar_dxf
from ..models import Configuracao, SistemaLaje
from ..paginacao import paginar_painel, resumo_vigotas

router = APIRouter(prefix="/api/projeto", tags=["projeto"], dependencies=[Depends(sessao_empresa)])

EXEMPLO = SAMPLES_DIR / "casa_exemplo.dxf"
# cada conversão de DWG pode usar até 1 GB: várias ao mesmo tempo derrubariam o servidor; as outras esperam a vez
_leituras = asyncio.Semaphore(int(os.getenv("LEITURAS_SIMULTANEAS", "2")))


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
    conteudo = await ler_ate(arquivo, MAX_UPLOAD_MB * 1024 * 1024, f"Arquivo maior que {MAX_UPLOAD_MB} MB.")
    try:
        # conversão e leitura levam segundos de CPU e bastante memória: fora do laço de eventos e poucas por vez
        async with _leituras:
            return await run_in_threadpool(_ler_planta, conteudo, dwg, None if unidade == "auto" else unidade)
    except (ErroDXF, ErroDWG) as exc:
        raise HTTPException(422, str(exc))


@router.get("/exemplo")
def exemplo():
    return importar_dxf(EXEMPLO.read_bytes(), "m")


@router.get("/exemplo.dxf")
def exemplo_arquivo():
    return FileResponse(EXEMPLO, filename="casa_exemplo.dxf", media_type="application/dxf")


MAIOR_PAINEL_M = 500  # o cálculo cresce com o tamanho: um painel de quilômetros prendia a CPU por minutos


class PainelEntrada(BaseModel):
    id: str = Field(max_length=40)
    nome: str = Field(max_length=120)
    pontos: list[list[float]] = Field(max_length=5000)
    sistema_id: int
    direcao: Literal["auto", "x", "y"] = "auto"


class PaginacaoEntrada(BaseModel):
    paineis: list[PainelEntrada] = Field(max_length=1000)


@router.post("/paginar")
def paginar(dados: PaginacaoEntrada, sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    calculo = db.query(Configuracao).filter(Configuracao.empresa_id == sessao.empresa_id).one().dados["calculo"]
    sistemas = {s.id: s for s in db.query(SistemaLaje).filter(SistemaLaje.empresa_id == sessao.empresa_id)}
    saida = []
    for painel in dados.paineis:
        sistema = sistemas.get(painel.sistema_id)
        if sistema is None:
            raise HTTPException(422, f"Sistema de laje {painel.sistema_id} não existe.")
        if len(painel.pontos) < 3 or any(len(p) != 2 for p in painel.pontos):
            raise HTTPException(422, f"O painel {painel.nome} precisa de pelo menos 3 pontos (x, y).")
        xs, ys = [p[0] for p in painel.pontos], [p[1] for p in painel.pontos]
        if max(max(xs) - min(xs), max(ys) - min(ys)) > MAIOR_PAINEL_M:
            raise HTTPException(422, f"O painel {painel.nome} passa de {MAIOR_PAINEL_M} m. Confira a unidade da planta.")
        resultado = paginar_painel(painel.pontos, _sistema_dict(sistema), calculo, painel.direcao)
        saida.append({**painel.model_dump(), "resultado": resultado})
    return {"paineis": saida, "producao": resumo_vigotas(saida)}


def _sistema_dict(s: SistemaLaje) -> dict:
    return {c.name: getattr(s, c.name) for c in SistemaLaje.__table__.columns}
