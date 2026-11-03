"""Leitura de arquivo enviado sem carregar mais que o limite na memória."""

from fastapi import HTTPException, UploadFile

BLOCO = 1024 * 1024


async def ler_ate(arquivo: UploadFile, limite: int, mensagem: str) -> bytes:
    """Lê em blocos e para assim que passa do limite (antes, um arquivo de vários GB ia inteiro para a memória)."""
    partes, total = [], 0
    while bloco := await arquivo.read(BLOCO):
        total += len(bloco)
        if total > limite:
            raise HTTPException(413, mensagem)
        partes.append(bloco)
    return b"".join(partes)
