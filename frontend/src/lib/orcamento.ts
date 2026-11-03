import type { Configuracao, ItemOrcamento, OpcoesOrcamento, Paginacao, Sistema } from "./tipos";

/**
 * Arredonda para centavos como no caixa (meio centavo sobe, longe do zero). `Math.round(v * 100) / 100` erra porque
 * 1,005 × 100 dá 100,4999… em ponto flutuante; aqui o ruído sai com 15 algarismos e a vírgula anda como texto.
 */
export function centavos(v: number): number {
  if (!Number.isFinite(v) || Math.abs(v) < 0.005) return 0;
  const limpo = Number(Math.abs(v).toPrecision(15));
  const texto = String(limpo);
  if (texto.includes("e")) return Math.sign(v) * Math.round(limpo * 100) / 100; // fora da faixa de dinheiro
  return Math.sign(v) * Number(`${Math.round(Number(`${texto}e2`))}e-2`);
}
const r2 = centavos;

function item(descricao: string, quantidade: number, unidade: string, preco: number): ItemOrcamento {
  // o total sai da quantidade que aparece na proposta: Qtd × Preço tem que fechar com a linha
  const q = r2(quantidade);
  return { descricao, quantidade: q, unidade, preco, total: r2(q * preco) };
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
  for (const a of opcoes.adicionais ?? []) {
    const quantidade = a.fator !== undefined ? area * a.fator : a.quantidade;
    if (a.descricao.trim() && quantidade > 0) itens.push(item(a.descricao.trim(), quantidade, a.unidade, a.preco));
  }

  const subtotal = r2(itens.reduce((s, i) => s + i.total, 0));
  const desconto = Math.min(100, Math.max(0, opcoes.desconto_pct || 0));
  const total = r2(subtotal * (1 + opcoes.margem_pct / 100) * (1 - desconto / 100));
  return { itens, subtotal, total, area: r2(area) };
}

/**
 * Sistemas para editar um orçamento salvo: os do orçamento com os preços de quando foi feito, mais os sistemas ativos
 * hoje que ele não usava (para cômodos novos).
 */
export function sistemasParaEditar(doOrcamento: Sistema[], ativos: Sistema[]): Sistema[] {
  const usados = new Set(doOrcamento.map((s) => s.id));
  return [...doOrcamento, ...ativos.filter((s) => !usados.has(s.id))];
}

/** Os preços mudaram desde o orçamento? (compara a configuração e os sistemas que ele usa) */
export function precosMudaram(config: Configuracao, sistemas: Sistema[], configAtual: Configuracao, ativos: Sistema[]): boolean {
  if (JSON.stringify(config.precos) !== JSON.stringify(configAtual.precos)) return true;
  const atual = new Map(ativos.map((s) => [s.id, s]));
  return sistemas.some((s) => {
    const a = atual.get(s.id);
    return !!a && (a.preco_vigota_m !== s.preco_vigota_m || a.preco_bloco_un !== s.preco_bloco_un);
  });
}

/** Troca os preços pelos de hoje; sistema que não existe mais fica com o preço que tinha. */
export function atualizarPrecos(sistemas: Sistema[], ativos: Sistema[]): Sistema[] {
  const atual = new Map(ativos.map((s) => [s.id, s]));
  return sistemasParaEditar(sistemas.map((s) => atual.get(s.id) ?? s), ativos);
}
