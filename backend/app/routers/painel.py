"""Tela inicial: gestão (vendas, conversão, produção) e técnico (projetos, avisos) da fábrica."""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session, load_only

from ..auth import Sessao, sessao_empresa
from ..consultas import projetos_leves
from ..db import get_db
from ..models import Entrega, EntregaProjeto, MembroEquipe, Orcamento, Projeto, Usuario, Veiculo
from .projetos import ATIVOS, cota

router = APIRouter(prefix="/api/painel", tags=["painel"])

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
DIAS_FOLLOWUP = 7
PERIODOS = (30, 90, 365)


def _utc(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _buckets(dias: int, agora: datetime) -> tuple[list[dict], str]:
    """Faixas do gráfico: semanas para 30 e 90 dias, meses para 12 meses."""
    if dias <= 90:
        hoje = agora.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
        n = -(-dias // 7)
        faixas = []
        for i in range(n, 0, -1):
            inicio, fim = hoje - timedelta(days=7 * i), hoje - timedelta(days=7 * (i - 1))
            faixas.append({"inicio": inicio, "fim": fim, "rotulo": inicio.strftime("%d/%m")})
        return faixas, "semana"
    ano, mes = agora.year, agora.month
    faixas = []
    for _ in range(12):
        inicio = datetime(ano, mes, 1, tzinfo=timezone.utc)
        fim = datetime(ano + (mes == 12), mes % 12 + 1, 1, tzinfo=timezone.utc)
        faixas.insert(0, {"inicio": inicio, "fim": fim, "rotulo": f"{MESES[mes - 1]}/{str(ano)[2:]}"})
        ano, mes = (ano, mes - 1) if mes > 1 else (ano - 1, 12)
    return faixas, "mes"


def _r(v: float) -> float:
    return round(v or 0, 2)


@router.get("")
def painel(dias: int = Query(90), sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    if dias not in PERIODOS:
        raise HTTPException(422, "Período inválido. Use 30, 90 ou 365 dias.")
    agora = datetime.now(timezone.utc)
    faixas, agrupamento = _buckets(dias, agora)
    inicio = faixas[0]["inicio"]
    anterior = inicio - (agora - inicio)

    campos = (Orcamento.id, Orcamento.numero, Orcamento.cliente, Orcamento.obra, Orcamento.telefone, Orcamento.status,
              Orcamento.total, Orcamento.area_m2, Orcamento.criado_em, Orcamento.status_em, Orcamento.criado_por_id,
              Orcamento.resumo)
    da_fabrica = Orcamento.empresa_id == sessao.empresa_id

    def orcamentos(*filtros, ordem=Orcamento.criado_em.desc(), limite: int | None = None) -> list[Orcamento]:
        q = db.query(Orcamento).options(load_only(*campos)).filter(da_fabrica, *filtros).order_by(ordem)
        lista = (q.limit(limite) if limite else q).all()
        for o in lista:
            o.criado_em, o.status_em = _utc(o.criado_em), _utc(o.status_em)
        return lista

    # só o que cai no período (e no período anterior, para comparar): com anos de orçamentos, ler tudo pesava
    todos = orcamentos(or_(Orcamento.criado_em >= anterior,
                           and_(Orcamento.status.in_(("aprovado", "perdido")), Orcamento.status_em >= anterior)))
    criados = [o for o in todos if o.criado_em >= inicio]
    criados_ant = [o for o in todos if anterior <= o.criado_em < inicio]
    aprovados = [o for o in todos if o.status == "aprovado" and o.status_em >= inicio]
    aprovados_ant = [o for o in todos if o.status == "aprovado" and anterior <= o.status_em < inicio]
    perdidos = [o for o in todos if o.status == "perdido" and o.status_em >= inicio]

    vendido = sum(o.total for o in aprovados)
    m2_vendido = sum(o.area_m2 for o in aprovados)
    decididos = len(aprovados) + len(perdidos)

    kpis = {
        "orcado": _r(sum(o.total for o in criados)),
        "orcado_ant": _r(sum(o.total for o in criados_ant)),
        "orcamentos": len(criados),
        "orcamentos_ant": len(criados_ant),
        "vendido": _r(vendido),
        "vendido_ant": _r(sum(o.total for o in aprovados_ant)),
        "aprovados": len(aprovados),
        "m2_vendido": _r(m2_vendido),
        "decididos": decididos,
        "conversao": round(len(aprovados) / decididos, 4) if decididos else None,
        "ticket_medio": _r(vendido / len(aprovados)) if aprovados else None,
        "preco_m2": _r(vendido / m2_vendido) if m2_vendido else None,
    }

    serie = []
    for f in faixas:
        serie.append({
            "rotulo": f["rotulo"],
            "inicio": f["inicio"].date().isoformat(),
            "orcado": _r(sum(o.total for o in criados if f["inicio"] <= o.criado_em < f["fim"])),
            "vendido": _r(sum(o.total for o in aprovados if f["inicio"] <= o.status_em < f["fim"])),
        })

    nomes = dict(db.query(Usuario.id, Usuario.nome).filter(
        Usuario.id.in_({o.criado_por_id for o in criados if o.criado_por_id})).all())
    por_vendedor: dict = defaultdict(lambda: {"orcamentos": 0, "aprovados": 0, "perdidos": 0, "vendido": 0.0})
    for o in criados:
        v = por_vendedor[nomes.get(o.criado_por_id, "Sem autor")]
        v["orcamentos"] += 1
        if o.status == "aprovado":
            v["aprovados"] += 1
            v["vendido"] += o.total
        elif o.status == "perdido":
            v["perdidos"] += 1
    vendedores = sorted(
        ({"nome": nome, **v, "vendido": _r(v["vendido"]),
          "conversao": round(v["aprovados"] / (v["aprovados"] + v["perdidos"]), 4)
          if v["aprovados"] + v["perdidos"] else None}
         for nome, v in por_vendedor.items()),
        key=lambda v: (-v["vendido"], -v["orcamentos"]))

    sistemas: dict = defaultdict(lambda: {"area_m2": 0.0, "vigotas_ml": 0.0})
    producao: dict = defaultdict(lambda: defaultdict(int))
    for o in aprovados:
        for s in (o.resumo or {}).get("sistemas", []):
            sistemas[s["nome"]]["area_m2"] += s.get("area_m2", 0)
            sistemas[s["nome"]]["vigotas_ml"] += s.get("vigotas_ml", 0)

    # o que falta fabricar: ordens de fabricação emitidas ou em produção (independe do período)
    abertos = projetos_leves(db, Projeto.empresa_id == sessao.empresa_id, Projeto.status.in_(("emitido", "em_producao")),
                             chaves=("sistemas", "producao"))
    for p in abertos:
        nomes_sis = {s.get("id"): s.get("nome") for s in (p.dados or {}).get("sistemas", [])}
        for linha in (p.dados or {}).get("producao", []):
            nome = nomes_sis.get(linha["sistema_id"], f"Sistema {linha['sistema_id']}")
            producao[nome][linha["comprimento_m"]] += linha.get("quantidade", 0)
    # m² vendidos (de sempre) que ainda não viraram OF: só números, somados por orçamento no banco
    emitida = (db.query(Projeto.orcamento_id, func.sum(Projeto.area_m2).label("area"))
               .filter(Projeto.empresa_id == sessao.empresa_id, Projeto.status.in_(ATIVOS))
               .group_by(Projeto.orcamento_id).subquery())
    saldo_m2 = sum(max(0.0, (area or 0) - (feita or 0)) for area, feita in
                   db.query(Orcamento.area_m2, emitida.c.area).outerjoin(emitida, emitida.c.orcamento_id == Orcamento.id)
                   .filter(da_fabrica, Orcamento.status == "aprovado"))
    projetos_periodo = (db.query(func.count(Projeto.id))
                        .filter(Projeto.empresa_id == sessao.empresa_id, Projeto.criado_em >= inicio,
                                Projeto.status != "cancelado").scalar())

    projetos = [o for o in criados if (o.resumo or {}).get("ambientes")]
    com_avisos = [o for o in criados if (o.resumo or {}).get("avisos")]

    return {
        "periodo": {"dias": dias, "inicio": inicio.date().isoformat(), "agrupamento": agrupamento},
        "kpis": kpis,
        "serie": serie,
        "vendedores": vendedores,
        "sistemas": sorted(({"nome": n, "area_m2": _r(v["area_m2"]), "vigotas_ml": _r(v["vigotas_ml"])}
                            for n, v in sistemas.items()), key=lambda s: -s["area_m2"]),
        "producao": sorted(
            ({"nome": nome,
              "total_un": sum(linhas.values()),
              "total_ml": _r(sum(c * q for c, q in linhas.items())),
              "linhas": [{"comprimento_m": c, "quantidade": q} for c, q in sorted(linhas.items(), reverse=True)]}
             for nome, linhas in producao.items()),
            key=lambda p: -p["total_ml"]),
        "followup": [
            {"id": o.id, "numero": o.numero, "cliente": o.cliente, "telefone": o.telefone, "total": _r(o.total),
             "dias": (agora - o.status_em).days}
            for o in orcamentos(Orcamento.status == "enviado", Orcamento.status_em <= agora - timedelta(days=DIAS_FOLLOWUP),
                                ordem=Orcamento.status_em, limite=8)
        ],
        "tecnico": {
            "projetos": len(projetos),
            "ambientes": sum(o.resumo.get("ambientes", 0) for o in projetos),
            "area_media_m2": _r(sum(o.area_m2 for o in projetos) / len(projetos)) if projetos else None,
            "vao_max_m": max((o.resumo.get("vao_max_m", 0) for o in projetos), default=None),
            "com_avisos": len(com_avisos),
            "projetos_emitidos": projetos_periodo,
            "ofs_abertas": len(abertos),
            "saldo_m2": _r(saldo_m2),
        },
        "avisos": [{"id": o.id, "numero": o.numero, "cliente": o.cliente, "avisos": o.resumo["avisos"][:3],
                    "total_avisos": len(o.resumo["avisos"])} for o in com_avisos[:6]],
        "cota": cota(db, sessao.empresa_id),
        "logistica": _logistica(db, sessao.empresa_id, agora.date()),
        "recentes": [
            {"id": o.id, "numero": o.numero, "cliente": o.cliente, "obra": o.obra, "status": o.status,
             "area_m2": _r(o.area_m2), "total": _r(o.total), "ambientes": (o.resumo or {}).get("ambientes", 0),
             "sistemas": [s["nome"] for s in (o.resumo or {}).get("sistemas", [])],
             "vao_max_m": (o.resumo or {}).get("vao_max_m"), "criado_em": o.criado_em.isoformat()}
            for o in orcamentos(limite=6)
        ],
    }


def _logistica(db: Session, empresa_id: int, hoje) -> dict:
    proximas = (db.query(Entrega).filter(Entrega.empresa_id == empresa_id, Entrega.status.in_(("programada", "em_rota")))
                .order_by(Entrega.data, Entrega.numero).all())
    em_entrega = (db.query(EntregaProjeto.projeto_id).join(Entrega, Entrega.id == EntregaProjeto.entrega_id)
                  .filter(Entrega.empresa_id == empresa_id, Entrega.status != "cancelada"))
    a_programar = (db.query(func.count(Projeto.id))
                   .filter(Projeto.empresa_id == empresa_id, Projeto.status.in_(("emitido", "em_producao", "produzido")),
                           Projeto.id.not_in(em_entrega)).scalar())
    veiculos = dict(db.query(Veiculo.id, Veiculo.nome).filter(Veiculo.empresa_id == empresa_id).all())
    motoristas = dict(db.query(MembroEquipe.id, MembroEquipe.nome).filter(MembroEquipe.empresa_id == empresa_id).all())

    def cliente(e: Entrega) -> str:
        p = projetos_leves(db, EntregaProjeto.entrega_id == e.id,
                           ajustar=lambda q: q.join(EntregaProjeto, EntregaProjeto.projeto_id == Projeto.id))
        return (p[0].dados.get("orcamento") or {}).get("cliente", "") if p else ""

    return {
        "hoje": sum(1 for e in proximas if e.data == hoje),
        "atrasadas": sum(1 for e in proximas if e.data < hoje),
        "a_programar": a_programar,
        "proximas": [{"id": e.id, "numero": e.numero, "data": e.data.isoformat(), "periodo": e.periodo,
                      "status": e.status, "cliente": cliente(e), "cidade": (e.endereco or {}).get("cidade", ""),
                      "veiculo": veiculos.get(e.veiculo_id), "motorista": motoristas.get(e.motorista_id),
                      "peso_kg": e.peso_kg} for e in proximas[:6]],
    }
