import type { Configuracao, ItemOrcamento, OpcoesOrcamento, Paginacao, Sistema } from "./tipos";

const r2 = (v: number) => Math.round(v * 100) / 100;

function item(descricao: string, quantidade: number, unidade: string, preco: number): ItemOrcamento {
  return { descricao, quantidade: r2(quantidade), unidade, preco, total: r2(quantidade * preco) };
}

/** Converte a paginação em itens de orçamento com os preços da fábrica. */
export function montarItens(
  paginacao: Paginacao,
  sistemas: Sistema[],
  config: Configuracao,
  opcoes: OpcoesOrcamento,
): { itens: ItemOrcamento[]; subtotal: number; total: number; area: number } {
  const porSistema = new Map<number, { ml: number; blocos: number }>();
  let concreto = 0;
  let tela = 0;
  let escoras = 0;
  let area = 0;

  for (const p of paginacao.paineis) {
    const q = p.resultado.quantitativos;
    const acc = porSistema.get(p.sistema_id) ?? { ml: 0, blocos: 0 };
    acc.ml += q.vigotas_ml;
    acc.blocos += q.blocos_un;
    porSistema.set(p.sistema_id, acc);
    concreto += q.concreto_m3;
    tela += q.tela_paineis;
    escoras += q.escoras_un; // a laje inteira é concretada de uma vez: todas as escoras ao mesmo tempo
    area += p.resultado.area_m2;
  }

  const itens: ItemOrcamento[] = [];
  for (const [id, acc] of porSistema) {
    const s = sistemas.find((x) => x.id === id);
    if (!s) continue;
    itens.push(item(`Vigotas treliçadas · ${s.nome}`, acc.ml, "m", s.preco_vigota_m));
    itens.push(item(`Blocos de ${s.enchimento} · ${s.nome}`, acc.blocos, "un", s.preco_bloco_un));
  }
  if (opcoes.incluir_concreto) itens.push(item("Concreto da capa", concreto, "m³", config.precos.concreto_m3));
  if (opcoes.incluir_tela) itens.push(item("Tela soldada (painel 2,0 × 3,0 m)", tela, "pç", config.precos.tela_painel));
  if (opcoes.incluir_escoras) itens.push(item("Escoras metálicas (locação)", escoras, "un", config.precos.escora_un));
  if (opcoes.distancia_km > 0) itens.push(item("Frete até a obra", opcoes.distancia_km, "km", config.precos.frete_km));

  const subtotal = r2(itens.reduce((s, i) => s + i.total, 0));
  const total = r2(subtotal * (1 + opcoes.margem_pct / 100) * (1 - opcoes.desconto_pct / 100));
  return { itens, subtotal, total, area: r2(area) };
}
