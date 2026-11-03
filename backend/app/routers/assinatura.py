"""Assinatura da fábrica pelo Asaas: situação e faturas, assinar, trocar de plano, cancelar e o aviso (webhook)."""

from __future__ import annotations

import hmac
import logging
import re
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Body, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import asaas, config
from ..assinatura import NOMES_PLANOS, PRECOS, aplicar_evento, fim_do_periodo, hoje, situacao
from ..auth import LIMITE_PROJETOS_MES, LIMITE_USUARIOS, Sessao, exigir
from ..contas import usuarios_ativos
from ..db import get_db
from ..historico import moeda, registrar, registrar_sistema
from ..models import Empresa

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/assinatura", tags=["assinatura"])
gerenciar = exigir("assinatura.gerenciar", mesmo_bloqueada=True)

Plano = Literal["basico", "profissional", "fabrica"]
Forma = Literal["UNDEFINED", "PIX", "BOLETO", "CREDIT_CARD"]


def _planos() -> list[dict]:
    return [{"id": p, "nome": NOMES_PLANOS[p], "valor": PRECOS[p], "usuarios": LIMITE_USUARIOS[p],
             "projetos_mes": LIMITE_PROJETOS_MES[p]} for p in PRECOS]


def _descricao(plano: str) -> str:
    return f"LajeCAD · plano {NOMES_PLANOS[plano]}"


def _cabe_no_plano(db: Session, empresa: Empresa, plano: str) -> None:
    limite = LIMITE_USUARIOS[plano]
    ativos = usuarios_ativos(db, empresa.id)
    if limite is not None and ativos > limite:
        raise HTTPException(409, f"O plano {NOMES_PLANOS[plano]} permite até {limite} usuários ativos e a fábrica "
                                 f"tem {ativos}. Desative alguém em Usuários antes de mudar.")


def _erro(exc: asaas.ErroAsaas) -> HTTPException:
    return HTTPException(502, str(exc))


@router.get("")
def ver(sessao: Sessao = Depends(gerenciar), db: Session = Depends(get_db)):
    e = sessao.empresa
    faturas, erro = [], None
    if e.asaas_assinatura and asaas.ativo():
        try:
            faturas = asaas.cobrancas(e.asaas_assinatura)
        except asaas.ErroAsaas as exc:
            erro = str(exc)
    return {"situacao": situacao(e), "planos": _planos(), "faturas": faturas, "erro_faturas": erro,
            "cobranca_disponivel": asaas.ativo(), "cpf_cnpj": e.cnpj, "tolerancia_dias": config.ASSINATURA_TOLERANCIA_DIAS}


class Assinar(BaseModel):
    plano: Plano
    cpf_cnpj: str = Field(min_length=11, max_length=20)
    forma: Forma = "UNDEFINED"  # UNDEFINED: a pessoa escolhe Pix, boleto ou cartão na fatura


@router.post("")
def assinar(dados: Assinar, sessao: Sessao = Depends(gerenciar), db: Session = Depends(get_db)):
    e = sessao.empresa
    if not asaas.ativo():
        raise HTTPException(503, "A cobrança automática ainda não está configurada. Fale com o suporte do LajeCAD.")
    if e.assinatura == "isenta":
        raise HTTPException(409, "Esta fábrica é isenta de mensalidade.")
    if e.asaas_assinatura:
        raise HTTPException(409, "A fábrica já tem uma assinatura. Para mudar de plano, use Trocar de plano.")
    documento = re.sub(r"\D", "", dados.cpf_cnpj)
    if len(documento) not in (11, 14):
        raise HTTPException(422, "Informe um CPF (11 dígitos) ou CNPJ (14 dígitos).")
    _cabe_no_plano(db, e, dados.plano)

    dia = hoje()
    s = situacao(e, dia)
    # quem ainda está liberado (teste ou período já pago) só paga quando esse prazo acaba
    if e.assinatura == "teste" and s["liberada"]:
        vencimento, novo_status = max(e.teste_ate, dia), "teste"
    elif e.assinatura == "cancelada" and s["liberada"] and e.acesso_ate:
        vencimento, novo_status = e.acesso_ate + timedelta(days=1), "ativa"
    else:
        vencimento, novo_status = dia, "pendente"

    try:
        if not e.asaas_cliente:
            e.asaas_cliente = asaas.criar_cliente(e.nome, documento, sessao.usuario.email, f"empresa-{e.id}")
            db.commit()  # guardado já: se a assinatura falhar, a próxima tentativa não cria outro cliente no Asaas
        e.asaas_assinatura = asaas.criar_assinatura(e.asaas_cliente, PRECOS[dados.plano], vencimento.isoformat(),
                                                    dados.forma, _descricao(dados.plano), f"empresa-{e.id}")
    except asaas.ErroAsaas as exc:
        raise _erro(exc)
    e.plano, e.assinatura, e.acesso_ate = dados.plano, novo_status, None
    if not e.cnpj:
        e.cnpj = dados.cpf_cnpj.strip()
    registrar(db, sessao, "assinatura", e.id, "assinou",
              f"Assinou o plano {NOMES_PLANOS[dados.plano]} ({moeda(PRECOS[dados.plano])}/mês), "
              f"primeira fatura em {vencimento:%d/%m/%Y}")
    db.commit()
    faturas = []
    try:
        faturas = asaas.cobrancas(e.asaas_assinatura)
    except asaas.ErroAsaas:
        pass  # a fatura aparece na tela quando o Asaas responder
    return {"situacao": situacao(e), "faturas": faturas,
            "link": next((f["link"] for f in faturas if f.get("link")), None)}


class TrocaPlano(BaseModel):
    plano: Plano


@router.post("/plano")
def trocar_plano(dados: TrocaPlano, sessao: Sessao = Depends(gerenciar), db: Session = Depends(get_db)):
    e = sessao.empresa
    if e.assinatura == "isenta":
        raise HTTPException(409, "Fábrica isenta: o plano é definido pelo suporte do LajeCAD.")
    if dados.plano == e.plano:
        return {"situacao": situacao(e)}
    _cabe_no_plano(db, e, dados.plano)
    if e.asaas_assinatura:
        try:
            asaas.alterar_assinatura(e.asaas_assinatura, PRECOS[dados.plano], _descricao(dados.plano))
        except asaas.ErroAsaas as exc:
            raise _erro(exc)
    antes, e.plano = e.plano, dados.plano
    registrar(db, sessao, "assinatura", e.id, "plano",
              f"Mudou o plano: {NOMES_PLANOS[antes]} → {NOMES_PLANOS[dados.plano]} ({moeda(PRECOS[dados.plano])}/mês)")
    db.commit()
    return {"situacao": situacao(e)}


@router.delete("")
def cancelar(sessao: Sessao = Depends(gerenciar), db: Session = Depends(get_db)):
    e = sessao.empresa
    if not e.asaas_assinatura:
        raise HTTPException(409, "A fábrica não tem assinatura para cancelar.")
    try:
        fim = fim_do_periodo(e, asaas.cobrancas(e.asaas_assinatura))
        asaas.cancelar_assinatura(e.asaas_assinatura)
    except asaas.ErroAsaas as exc:
        raise _erro(exc)
    e.asaas_assinatura = None
    if e.assinatura != "teste":  # no teste, cancelar só desiste da cobrança: o teste segue até o fim
        e.assinatura, e.acesso_ate = "cancelada", fim
    registrar(db, sessao, "assinatura", e.id, "cancelou",
              "Cancelou a assinatura" + (f"; acesso até {fim:%d/%m/%Y}" if fim else ""))
    db.commit()
    return {"situacao": situacao(e)}


@router.post("/webhook")
def webhook(corpo: dict | None = Body(default=None), asaas_access_token: str = Header(default=""),
            db: Session = Depends(get_db)):
    """Aviso do Asaas (pagamento recebido, vencido, assinatura removida). Configurar no Asaas com o mesmo token."""
    esperado = config.ASAAS_WEBHOOK_TOKEN
    if not esperado:
        raise HTTPException(503, "Webhook do Asaas não configurado (ASAAS_WEBHOOK_TOKEN).")
    if not hmac.compare_digest(asaas_access_token.encode(), esperado.encode()):
        raise HTTPException(401, "Token do webhook inválido.")
    corpo = corpo or {}
    evento = str(corpo.get("event") or "")
    cobranca = corpo.get("payment") if isinstance(corpo.get("payment"), dict) else {}
    assinatura = corpo.get("subscription") if isinstance(corpo.get("subscription"), dict) else {}
    id_assinatura = cobranca.get("subscription") or assinatura.get("id")
    # sempre 200 para o que não é nosso: o Asaas pausa a fila de avisos depois de muitas respostas de erro
    if not id_assinatura:
        return {"ok": True, "ignorado": "sem assinatura"}
    e = db.query(Empresa).filter(Empresa.asaas_assinatura == str(id_assinatura)).one_or_none()
    if e is None:
        return {"ok": True, "ignorado": "assinatura desconhecida"}
    if evento == "PAYMENT_OVERDUE" and cobranca.get("id"):
        try:  # aviso de atraso que chega depois do pagamento não pode bloquear a fábrica
            if asaas.situacao_cobranca(cobranca["id"]) in ("RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH"):
                return {"ok": True, "ignorado": "cobrança já paga"}
        except asaas.ErroAsaas:
            log.warning("Não deu para conferir a cobrança %s no Asaas; seguindo o aviso.", cobranca["id"])
    frase = aplicar_evento(e, evento, cobranca)
    if frase:
        registrar_sistema(db, e.id, "assinatura", e.id, evento.lower()[:40], frase)
        log.info("Assinatura da empresa %s: %s", e.id, frase)
    db.commit()
    return {"ok": True}
