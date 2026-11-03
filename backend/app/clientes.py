"""Ligação entre orçamento e cliente: o vendedor não precisa cadastrar antes de orçar."""

from __future__ import annotations

import re
import unicodedata

from sqlalchemy.orm import Session

from .models import Cliente


def sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()


def chave(nome: str, telefone: str) -> tuple[str, str]:
    """Mesmo cliente = mesmo nome (sem diferença de maiúsculas, acentos e espaços) e mesmo telefone (só os dígitos)."""
    return sem_acento(" ".join((nome or "").split())).casefold(), re.sub(r"\D", "", telefone or "")


def vincular(db: Session, empresa_id: int, nome: str, telefone: str = "", cidade: str = "",
             cliente_id: int | None = None) -> Cliente | None:
    """Cliente do orçamento: o escolhido na lista (se for desta fábrica), senão um igual já cadastrado, senão um novo."""
    if cliente_id is not None:
        c = db.get(Cliente, cliente_id)
        if c is not None and c.empresa_id == empresa_id:
            return c
    if not (nome or "").strip():
        return None
    procurado = chave(nome, telefone)
    candidatos = db.query(Cliente).filter(Cliente.empresa_id == empresa_id).all()
    for c in candidatos:
        nome_c, tel_c = chave(c.nome, c.telefone)
        # sem telefone no orçamento, basta o nome; com telefone, os dois precisam bater
        if nome_c == procurado[0] and (not procurado[1] or not tel_c or tel_c == procurado[1]):
            if not c.telefone and telefone:
                c.telefone = telefone
            if not c.cidade and cidade:
                c.cidade = cidade
            return c
    c = Cliente(empresa_id=empresa_id, nome=" ".join(nome.split()), telefone=telefone or "", cidade=cidade or "")
    db.add(c)
    db.flush()
    return c
