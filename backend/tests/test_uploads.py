"""Envio de arquivo grande para no limite, sem ler o resto (bug encontrado na revisão de código)."""

import asyncio

import pytest
from fastapi import HTTPException

from app.uploads import BLOCO, ler_ate


class ArquivoInfinito:
    """Finge um envio de muitos GB e conta quanto foi lido."""

    def __init__(self):
        self.lido = 0

    async def read(self, n: int = -1) -> bytes:
        assert n > 0, "leu o arquivo inteiro de uma vez"
        self.lido += n
        return b"x" * n


def test_arquivo_maior_que_o_limite_para_de_ser_lido_no_limite():
    # bug: `await arquivo.read()` punha o arquivo inteiro na memória e só depois comparava com o limite
    arquivo = ArquivoInfinito()
    with pytest.raises(HTTPException) as erro:
        asyncio.run(ler_ate(arquivo, 3 * BLOCO, "grande demais"))
    assert erro.value.status_code == 413 and arquivo.lido <= 4 * BLOCO


def test_upload_grande_responde_413(c, nova_fabrica):
    _, h, _ = nova_fabrica()
    r = c.post("/api/empresa/logo", headers=h, files={"arquivo": ("logo.png", b"\x89PNG" + b"0" * 600_000, "image/png")})
    assert r.status_code == 413
