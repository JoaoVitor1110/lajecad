"""Registro do histórico. Chamar antes do commit da mudança, para os dois irem juntos."""

from __future__ import annotations

from sqlalchemy.orm import Session

from .auth import Sessao
from .models import Evento

STATUS_ORCAMENTO = {"rascunho": "Rascunho", "enviado": "Enviado", "aprovado": "Aprovado", "perdido": "Perdido"}
STATUS_PROJETO = {"emitido": "Emitido", "em_producao": "Em produção", "produzido": "Produzido", "entregue": "Entregue",
                  "cancelado": "Cancelado"}
STATUS_ENTREGA = {"programada": "Programada", "em_rota": "Em rota", "entregue": "Entregue", "cancelada": "Cancelada"}


def registrar(db: Session, sessao: Sessao, entidade: str, entidade_id: int | None, acao: str, resumo: str,
              detalhes: dict | None = None) -> None:
    db.add(Evento(empresa_id=sessao.empresa_id, usuario_id=sessao.usuario.id, usuario_nome=sessao.usuario.nome,
                  entidade=entidade, entidade_id=entidade_id, acao=acao, resumo=resumo[:300], detalhes=detalhes or {}))


def diferencas(antes: dict, depois: dict, rotulos: dict[str, str]) -> dict:
    """Campos que mudaram, {campo: {"de": ..., "para": ...}}, só entre os de `rotulos`."""
    return {k: {"de": antes.get(k), "para": depois.get(k)} for k in rotulos if antes.get(k) != depois.get(k)}


def frase_mudancas(mudou: dict, rotulos: dict[str, str]) -> str:
    return ", ".join(rotulos[k] for k in mudou)


def moeda(v: float) -> str:
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def registrar_sistema(db: Session, empresa_id: int, entidade: str, entidade_id: int | None, acao: str, resumo: str,
                      quem: str = "Asaas", detalhes: dict | None = None) -> None:
    """Registro sem usuário: avisos automáticos (cobrança, pagamento)."""
    db.add(Evento(empresa_id=empresa_id, usuario_id=None, usuario_nome=quem, entidade=entidade,
                  entidade_id=entidade_id, acao=acao, resumo=resumo[:300], detalhes=detalhes or {}))
