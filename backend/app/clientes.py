"""Ligação entre orçamento e cliente: o vendedor não precisa cadastrar antes de orçar."""

from __future__ import annotations

from sqlalchemy.orm import Session

from .models import Cliente, so_digitos, texto_busca


def chave(nome: str, telefone: str) -> tuple[str, str]:
    """Mesmo cliente = mesmo nome (sem diferença de maiúsculas, acentos e espaços) e mesmo telefone (só os dígitos)."""
    return texto_busca(nome), so_digitos(telefone)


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
    # só os de mesmo nome (pelo índice), não a lista inteira da fábrica
    candidatos = (db.query(Cliente).filter(Cliente.empresa_id == empresa_id, Cliente.nome_busca == procurado[0])
                  .order_by(Cliente.id).all())
    for c in candidatos:
        tel_c = so_digitos(c.telefone)
        # sem telefone no orçamento, basta o nome; com telefone, os dois precisam bater
        if not procurado[1] or not tel_c or tel_c == procurado[1]:
            if not c.telefone and telefone:
                c.telefone = telefone
            if not c.cidade and cidade:
                c.cidade = cidade
            return c
    c = Cliente(empresa_id=empresa_id, nome=" ".join(nome.split()), telefone=telefone or "", cidade=cidade or "")
    db.add(c)
    db.flush()
    return c
