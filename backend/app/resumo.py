"""Resumo compacto de um orçamento, guardado ao salvar, para o painel não precisar abrir a planta inteira."""

from collections import defaultdict


def resumir(dados: dict) -> dict:
    paginacao = (dados or {}).get("paginacao") or {}
    paineis = paginacao.get("paineis") or []
    nomes = {s.get("id"): s.get("nome", f"Sistema {s.get('id')}") for s in (dados or {}).get("sistemas") or []}

    sistemas: dict = defaultdict(lambda: {"area_m2": 0.0, "vigotas_ml": 0.0, "vigotas_un": 0})
    avisos, vao_max = [], 0.0
    for p in paineis:
        r = p.get("resultado") or {}
        q = r.get("quantitativos") or {}
        s = sistemas[p.get("sistema_id")]
        s["area_m2"] += r.get("area_m2", 0) or 0
        s["vigotas_ml"] += q.get("vigotas_ml", 0) or 0
        s["vigotas_un"] += q.get("vigotas_un", 0) or 0
        vao_max = max(vao_max, r.get("vao_maximo_m", 0) or 0)
        avisos += [f"{p.get('nome', 'Ambiente')}: {a}" for a in r.get("avisos") or []]

    return {
        "ambientes": len(paineis),
        "vao_max_m": round(vao_max, 3),
        "avisos": avisos,
        "sistemas": [
            {"id": sid, "nome": nomes.get(sid, f"Sistema {sid}"), "area_m2": round(v["area_m2"], 2),
             "vigotas_ml": round(v["vigotas_ml"], 2), "vigotas_un": v["vigotas_un"]}
            for sid, v in sistemas.items()
        ],
        "producao": [
            {"sistema_id": linha.get("sistema_id"), "nome": nomes.get(linha.get("sistema_id"), "?"),
             "comprimento_m": linha.get("comprimento_m"), "quantidade": linha.get("quantidade")}
            for linha in paginacao.get("producao") or []
        ],
    }
