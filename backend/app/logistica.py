"""Itens e peso que sobem no caminhão, calculados a partir dos projetos (OF)."""

from collections import defaultdict

PESO_VIGOTA_PADRAO = 10.5
PESO_BLOCO_PADRAO = 0.35
PESO_TELA_PADRAO = 6.0
PESO_ESCORA_PADRAO = 12.0


def itens_da_carga(projetos: list, sistemas: dict, calculo: dict, levar: dict) -> tuple[list[dict], float]:
    """Monta a lista de carga por projeto. `sistemas` vem do cadastro atual (pesos por metro e por bloco).

    Vigotas sempre vão; blocos, tela e escoras só quando `levar` pedir (às vezes o cliente compra por fora).
    """
    peso_tela = calculo.get("peso_tela_painel_kg", PESO_TELA_PADRAO)
    peso_escora = calculo.get("peso_escora_kg", PESO_ESCORA_PADRAO)
    itens: list[dict] = []

    def item(projeto, categoria, descricao, quantidade, unidade, peso_un):
        itens.append({
            "projeto_id": projeto.id, "projeto_numero": projeto.numero, "categoria": categoria,
            "descricao": descricao, "quantidade": round(quantidade, 2), "unidade": unidade,
            "peso_kg": round(quantidade * peso_un, 1),
        })

    for p in projetos:
        dados = p.dados or {}
        nomes = {s.get("id"): s.get("nome") for s in dados.get("sistemas", [])}

        for linha in dados.get("producao", []):
            s = sistemas.get(linha["sistema_id"])
            kg_m = s.peso_vigota_kg_m if s else PESO_VIGOTA_PADRAO
            comp = linha["comprimento_m"]
            nome = nomes.get(linha["sistema_id"], f"Sistema {linha['sistema_id']}")
            item(p, "vigotas", f"Vigota {nome} · {comp:.2f} m".replace(".", ","), linha["quantidade"], "un", comp * kg_m)

        if levar.get("blocos", True):
            blocos: dict = defaultdict(int)
            for painel in dados.get("paineis", []):
                blocos[painel["sistema_id"]] += (painel.get("resultado") or {}).get("quantitativos", {}).get("blocos_un", 0)
            for sid, qtd in blocos.items():
                s = sistemas.get(sid)
                enchimento = s.enchimento if s else "enchimento"
                item(p, "blocos", f"Blocos de {enchimento} · {nomes.get(sid, f'Sistema {sid}')}", qtd, "un",
                     s.peso_bloco_kg if s else PESO_BLOCO_PADRAO)

        q = dados.get("quantitativos", {})
        if levar.get("tela", True) and q.get("tela_paineis"):
            item(p, "tela", "Tela soldada (painel 2,0 × 3,0 m)", q["tela_paineis"], "pç", peso_tela)
        if levar.get("escoras", True) and q.get("escoras_un"):
            item(p, "escoras", "Escoras metálicas", q["escoras_un"], "un", peso_escora)

    return itens, round(sum(i["peso_kg"] for i in itens), 1)
