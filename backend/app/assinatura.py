"""Regras da assinatura: preço dos planos, teste grátis, atraso tolerado e quem fica liberado."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from . import config
from .models import Empresa

PRECOS = {"basico": 600.00, "profissional": 1200.00, "fabrica": 2000.00}  # R$ por mês
NOMES_PLANOS = {"basico": "Básico", "profissional": "Profissional", "fabrica": "Fábrica"}


def hoje() -> date:
    return datetime.now(timezone.utc).date()


def iniciar_teste(empresa: Empresa, dia: date | None = None) -> None:
    empresa.assinatura = "teste"
    empresa.teste_ate = (dia or hoje()) + timedelta(days=config.ASSINATURA_TESTE_DIAS)


def situacao(empresa: Empresa, dia: date | None = None) -> dict:
    """Situação para as telas e para o bloqueio. `liberada` falso = modo só leitura (vê tudo, não altera nada)."""
    dia = dia or hoje()
    status = empresa.assinatura or "isenta"
    saida = {"status": status, "liberada": True, "aviso": None, "dias_restantes": None, "plano": empresa.plano,
             "valor": PRECOS.get(empresa.plano), "teste_ate": empresa.teste_ate.isoformat() if empresa.teste_ate else None,
             "tem_assinatura": bool(empresa.asaas_assinatura)}
    if status == "teste":
        restam = (empresa.teste_ate - dia).days if empresa.teste_ate else 0
        saida["dias_restantes"] = max(restam, 0)
        if restam < 0:
            saida["liberada"] = False
            saida["aviso"] = ("O teste grátis acabou e a primeira fatura ainda não foi paga. Assim que o pagamento "
                              "for confirmado, o acesso volta sozinho." if empresa.asaas_assinatura else
                              "O teste grátis acabou. Assine um plano para voltar a criar e alterar orçamentos.")
        elif restam <= 3 and not empresa.asaas_assinatura:
            saida["aviso"] = (f"O teste grátis acaba {'hoje' if restam == 0 else f'em {restam} dia' + ('s' if restam > 1 else '')}."
                              " Assine um plano para não perder o acesso.")
    elif status == "atrasada":
        atraso = (dia - empresa.atraso_desde).days if empresa.atraso_desde else 0
        restam = config.ASSINATURA_TOLERANCIA_DIAS - atraso
        saida["dias_restantes"] = max(restam, 0)
        if restam < 0:
            saida["liberada"] = False
            saida["aviso"] = "Assinatura com pagamento em atraso. Pague a fatura para voltar a criar e alterar."
        else:
            saida["aviso"] = (f"Pagamento em atraso. O sistema passa para modo só leitura em {restam} dia"
                              f"{'s' if restam != 1 else ''} se a fatura não for paga.")
    elif status == "pendente":
        saida["liberada"] = False
        saida["aviso"] = ("Assinatura criada. Pague a primeira fatura para liberar o sistema: assim que o pagamento "
                          "for confirmado, o acesso volta sozinho.")
    elif status == "cancelada":
        if empresa.acesso_ate and dia <= empresa.acesso_ate:
            saida["aviso"] = f"Assinatura cancelada. O acesso continua até {empresa.acesso_ate:%d/%m/%Y}."
        else:
            saida["liberada"] = False
            saida["aviso"] = "Assinatura cancelada. Assine um plano para voltar a criar e alterar."
    return saida


def aplicar_evento(empresa: Empresa, evento: str, cobranca: dict, dia: date | None = None) -> str | None:
    """Atualiza a situação pelo aviso do Asaas. Devolve a frase para o histórico, ou None se nada mudou."""
    dia = dia or hoje()
    vencimento = _data(cobranca.get("dueDate"))
    if evento in ("PAYMENT_RECEIVED", "PAYMENT_CONFIRMED"):
        if empresa.assinatura in ("isenta", "cancelada"):
            return None
        mudou = empresa.assinatura != "ativa" or empresa.atraso_desde is not None
        empresa.assinatura, empresa.atraso_desde = "ativa", None
        if mudou:
            return f"Pagamento confirmado pelo Asaas ({_moeda(cobranca.get('value'))}): assinatura ativa"
        return None
    if evento == "PAYMENT_OVERDUE":
        # só quem já pagou alguma vez ganha a tolerância; no teste e na primeira fatura o bloqueio já é pelo prazo
        if empresa.assinatura not in ("ativa", "atrasada"):
            return None
        primeiro = empresa.atraso_desde is None or (vencimento and vencimento < empresa.atraso_desde)
        empresa.assinatura = "atrasada"
        if primeiro:
            empresa.atraso_desde = vencimento or dia
            return f"Cobrança vencida em {empresa.atraso_desde:%d/%m/%Y} sem pagamento"
        return None
    if evento in ("SUBSCRIPTION_DELETED", "SUBSCRIPTION_INACTIVATED"):
        if empresa.assinatura == "cancelada":
            return None
        empresa.assinatura = "cancelada"
        empresa.acesso_ate = empresa.acesso_ate or dia
        return "Assinatura cancelada no Asaas"
    return None


def fim_do_periodo(empresa: Empresa, faturas: list[dict], dia: date | None = None) -> date | None:
    """Até quando quem cancela continua usando: fim do teste, ou um mês depois do vencimento da última fatura paga."""
    dia = dia or hoje()
    if empresa.assinatura == "teste":
        return empresa.teste_ate
    pagas = [d for f in faturas if f.get("status") in PAGAS and (d := _data(f.get("vencimento")))]
    if not pagas:
        return None
    fim = _mais_um_mes(max(pagas)) - timedelta(days=1)
    return fim if fim >= dia else None


PAGAS = {"RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH"}


def _mais_um_mes(d: date) -> date:
    ano, mes = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    for dia in (d.day, 30, 29, 28):  # 31/01 → 28/02 ou 29/02
        try:
            return date(ano, mes, dia)
        except ValueError:
            continue
    raise AssertionError


def _data(texto) -> date | None:
    try:
        return date.fromisoformat(texto) if texto else None
    except ValueError:
        return None


def _moeda(v) -> str:
    return f"R$ {float(v or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
