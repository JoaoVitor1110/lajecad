"""Cliente da API v3 do Asaas (clientes, assinaturas e cobranças), só com a biblioteca padrão."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from . import config

log = logging.getLogger(__name__)


class ErroAsaas(RuntimeError):
    pass


def ativo() -> bool:
    return bool(config.ASAAS_API_KEY)


def _chamar(metodo: str, caminho: str, corpo: dict | None = None) -> dict:
    if not ativo():
        raise ErroAsaas("Cobrança automática não configurada (ASAAS_API_KEY).")
    dados = json.dumps(corpo).encode() if corpo is not None else None
    pedido = urllib.request.Request(
        f"{config.ASAAS_URL}{caminho}", data=dados, method=metodo,
        headers={"access_token": config.ASAAS_API_KEY, "Content-Type": "application/json",
                 "Accept": "application/json", "User-Agent": "LajeCAD"})
    try:
        with urllib.request.urlopen(pedido, timeout=20) as resp:
            texto = resp.read().decode()
    except urllib.error.HTTPError as exc:
        detalhe = exc.read().decode(errors="replace")
        try:  # o Asaas devolve {"errors": [{"code": ..., "description": ...}]}
            detalhe = "; ".join(e.get("description", "") for e in json.loads(detalhe).get("errors", [])) or detalhe
        except (ValueError, AttributeError):
            pass
        log.warning("Asaas %s %s respondeu %s: %s", metodo, caminho, exc.code, detalhe)
        raise ErroAsaas(f"O Asaas recusou: {detalhe}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ErroAsaas("Não foi possível falar com o Asaas agora. Tente de novo em alguns minutos.") from exc
    return json.loads(texto) if texto else {}


def criar_cliente(nome: str, cpf_cnpj: str, email: str, referencia: str) -> str:
    r = _chamar("POST", "/customers", {"name": nome, "cpfCnpj": cpf_cnpj, "email": email,
                                       "externalReference": referencia, "notificationDisabled": False})
    return r["id"]


def criar_assinatura(cliente: str, valor: float, vencimento: str, forma: str, descricao: str, referencia: str) -> str:
    r = _chamar("POST", "/subscriptions", {"customer": cliente, "billingType": forma, "value": valor,
                                           "nextDueDate": vencimento, "cycle": "MONTHLY", "description": descricao,
                                           "externalReference": referencia})
    return r["id"]


def alterar_assinatura(assinatura: str, valor: float, descricao: str) -> None:
    # updatePendingPayments: a cobrança já gerada e não paga também passa a ter o valor novo
    _chamar("POST", f"/subscriptions/{assinatura}", {"value": valor, "description": descricao,
                                                      "updatePendingPayments": True})


def cancelar_assinatura(assinatura: str) -> None:
    _chamar("DELETE", f"/subscriptions/{assinatura}")


def cobrancas(assinatura: str) -> list[dict]:
    r = _chamar("GET", f"/subscriptions/{assinatura}/payments?limit=24")
    return [{"id": c.get("id"), "vencimento": c.get("dueDate"), "valor": c.get("value"), "status": c.get("status"),
             "link": c.get("invoiceUrl"), "forma": c.get("billingType")} for c in r.get("data", [])]


def situacao_cobranca(cobranca: str) -> str | None:
    """Status atual de uma cobrança (para não confiar num aviso que chegou fora de ordem)."""
    return _chamar("GET", f"/payments/{cobranca}").get("status")
