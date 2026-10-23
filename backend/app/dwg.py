"""Conversão de DWG para DXF com o lajecad-dwg2dxf (tools/dwg2dxf), feito sobre o acadrust.

O acadrust (MPL-2.0) é Rust puro, o que importa aqui: o arquivo vem de fora e é lido por ele. Mesmo assim o
conversor roda como programa separado, numa pasta temporária própria, com tempo e memória limitados.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

DWG2DXF = os.getenv("DWG2DXF", "lajecad-dwg2dxf")
TEMPO_MAX_S = 60
MEMORIA_MAX_BYTES = 1024**3

MENSAGEM_DXF = "No AutoCAD, use Salvar como › DXF e envie de novo."


class ErroDWG(ValueError):
    pass


def disponivel() -> bool:
    return shutil.which(DWG2DXF) is not None


def dwg_para_dxf(conteudo: bytes) -> bytes:
    # todo DWG começa com a versão: AC1009 (R12), AC1015 (2000), AC1018 (2004) ... AC1032 (2018)
    if not conteudo.startswith(b"AC1"):
        raise ErroDWG(f"Este arquivo não parece ser um DWG. {MENSAGEM_DXF}")
    with tempfile.TemporaryDirectory(prefix="lajecad-dwg-") as pasta:
        entrada, saida = Path(pasta) / "planta.dwg", Path(pasta) / "planta.dxf"
        entrada.write_bytes(conteudo)
        comando = [DWG2DXF, str(entrada), str(saida)]
        if shutil.which("prlimit"):
            comando = ["prlimit", f"--as={MEMORIA_MAX_BYTES}", f"--cpu={TEMPO_MAX_S}", "--", *comando]
        try:
            r = subprocess.run(comando, cwd=pasta, capture_output=True, timeout=TEMPO_MAX_S)
        except subprocess.TimeoutExpired as exc:
            raise ErroDWG(f"O DWG demorou demais para converter. {MENSAGEM_DXF}") from exc
        if r.returncode != 0 or not saida.exists() or saida.stat().st_size == 0:
            raise ErroDWG(f"Não consegui ler este DWG. {MENSAGEM_DXF}")
        return saida.read_bytes()
