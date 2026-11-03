import type { APIRequestContext, Browser, BrowserContextOptions, Page } from "@playwright/test";
import { existsSync } from "node:fs";
import { delimiter, join, resolve } from "node:path";
import { montarItens } from "../src/lib/orcamento";

export const CELULAR: BrowserContextOptions = { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true };
export const COMPUTADOR: BrowserContextOptions = { viewport: { width: 1440, height: 900 } };

const SENHA = "senha-forte-123";

async function json<T = any>(resposta: Promise<{ ok(): boolean; status(): number; text(): Promise<string>; json(): Promise<any> }>): Promise<T> {
  const r = await resposta;
  if (!r.ok()) throw new Error(`API ${r.status()}: ${await r.text()}`);
  return r.json();
}

function amanha(): string {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  return d.toISOString().slice(0, 10);
}

/** Orçamento rápido completo (cômodos paginados pela API, como a tela faz), aprovado se pedido. */
export async function orcamentoRapido(
  api: APIRequestContext, token: string, cliente: string, cidade: string, comodos: [string, number, number][], aprovar = true,
): Promise<{ id: number }> {
  const h = { Authorization: `Bearer ${token}` };
  const sistema = (await json<any[]>(api.get("/api/sistemas", { headers: h })))[1];
  const paineis = comodos.map(([nome, vao, larg], i) => ({
    id: `C${i + 1}`, nome, pontos: [[0, 0], [larg, 0], [larg, vao], [0, vao]], sistema_id: sistema.id, direcao: "y",
  }));
  const paginacao = await json(api.post("/api/projeto/paginar", { headers: h, data: { paineis } }));
  // mesmo cálculo e mesmo formato que a tela salva (preços congelados em dados.config, condições em dados.opcoes)
  const config = await json(api.get("/api/configuracao", { headers: h }));
  const opcoes = { incluir_concreto: false, incluir_tela: true, incluir_escoras: true, distancia_km: 0,
    margem_pct: config.comercial.margem_padrao, desconto_pct: 0 };
  const calculo = montarItens(paginacao, [sistema], config, opcoes);
  const o = await json(api.post("/api/orcamentos", {
    headers: h,
    data: {
      cliente, obra: "Sobrado", cidade, telefone: "(16) 99812-4410", status: "rascunho", area_m2: calculo.area, total: calculo.total,
      dados: {
        tipo: "rapido", planta: null, paginacao, sistemas: [sistema],
        comodos: comodos.map(([nome, vao, larg], i) => ({ id: `C${i + 1}`, nome, vao_m: vao, largura_m: larg, sistema_id: sistema.id })),
        opcoes, itens: calculo.itens, subtotal: calculo.subtotal, config,
      },
    },
  }));
  if (aprovar) await json(api.patch(`/api/orcamentos/${o.id}/status`, { headers: h, data: { status: "aprovado" } }));
  return o;
}

/** Orçamento pela planta de exemplo com as primeiras `n` lajes, no formato que a tela salva. */
export async function orcamentoPlanta(api: APIRequestContext, token: string, cliente: string, n = 2): Promise<{ id: number }> {
  const h = { Authorization: `Bearer ${token}` };
  const sistema = (await json<any[]>(api.get("/api/sistemas", { headers: h })))[1];
  const planta = await json(api.get("/api/projeto/exemplo", { headers: h }));
  const paineis = planta.ambientes.slice(0, n).map((a: any) => ({ id: a.id, nome: a.nome, pontos: a.pontos, sistema_id: sistema.id, direcao: "auto" }));
  const paginacao = await json(api.post("/api/projeto/paginar", { headers: h, data: { paineis } }));
  const config = await json(api.get("/api/configuracao", { headers: h }));
  const opcoes = { incluir_concreto: false, incluir_tela: true, incluir_escoras: true, distancia_km: 0,
    margem_pct: config.comercial.margem_padrao, desconto_pct: 0 };
  const calculo = montarItens(paginacao, [sistema], config, opcoes);
  return json(api.post("/api/orcamentos", {
    headers: h,
    data: {
      cliente, obra: "Casa térrea", cidade: "Franca - SP", telefone: "", status: "rascunho", area_m2: calculo.area, total: calculo.total,
      dados: { tipo: "planta", planta, paginacao, sistemas: [sistema], opcoes, itens: calculo.itens, subtotal: calculo.subtotal, config },
    },
  }));
}

/**
 * Cria pela API uma fábrica nova com dois orçamentos aprovados, três projetos (OF), um veículo e uma entrega
 * programada para amanhã. Devolve o token do dono para entrar nas telas já logado.
 */
export async function fabricaComDados(api: APIRequestContext): Promise<string> {
  const admin = await json(api.post("/api/auth/login", { data: { email: "suporte@lajecad.com.br", senha: "senha-do-suporte" } }));
  const email = `dono-${Date.now()}-${Math.floor(Math.random() * 1e6)}@teste.com.br`;
  const criada = await json(api.post("/api/admin/empresas", {
    headers: { Authorization: `Bearer ${admin.token}` },
    data: { nome: "Lajes Horizonte", plano: "fabrica", dono_nome: "Carla Souza", dono_email: email },
  }));
  const { token } = await json(api.post("/api/auth/definir-senha", { data: { token: criada.token, senha: SENHA } }));
  const h = { Authorization: `Bearer ${token}` };

  const o1 = await orcamentoRapido(api, token, "Construtora Silva Engenharia e Comércio", "Sertãozinho - SP", [["Laje garagem", 4.5, 8], ["Área gourmet", 3.8, 6]]);
  const o2 = await orcamentoRapido(api, token, "Marcos Pereira", "Ribeirão Preto - SP", [["Sala", 4, 5]]);
  const p1 = await json(api.post("/api/projetos", { headers: h, data: { orcamento_id: o1.id, paineis: ["C1"] } }));
  await json(api.post("/api/projetos", { headers: h, data: { orcamento_id: o1.id, paineis: ["C2"] } }));
  await json(api.post("/api/projetos", { headers: h, data: { orcamento_id: o2.id, paineis: ["C1"] } }));

  const veiculo = await json(api.post("/api/veiculos", {
    headers: h, data: { nome: "VW 24.250 (Munck)", placa: "EQX0D77", tipo: "Munck", capacidade_kg: 8000 },
  }));
  await json(api.post("/api/entregas", {
    headers: h,
    data: {
      projetos: [p1.id], data: amanha(), periodo: "tarde", veiculo_id: veiculo.id,
      endereco: { logradouro: "Av. Antônio Paschoal", numero: "1200", bairro: "Centro", cidade: "Sertãozinho - SP" },
      contato_nome: "Marcos", contato_telefone: "(16) 99812-4410",
    },
  }));
  return token;
}

/** Fábrica vazia (só o dono), para testes que mexem na assinatura. Devolve o id e o token do dono. */
export async function fabricaVazia(api: APIRequestContext, nome = "Lajes Teste"): Promise<{ id: number; token: string }> {
  const admin = await tokenAdmin(api);
  const email = `dono-${Date.now()}-${Math.floor(Math.random() * 1e6)}@teste.com.br`;
  const criada = await json(api.post("/api/admin/empresas", {
    headers: { Authorization: `Bearer ${admin}` },
    data: { nome, plano: "basico", dono_nome: "Dono Teste", dono_email: email },
  }));
  const { token } = await json(api.post("/api/auth/definir-senha", { data: { token: criada.token, senha: SENHA } }));
  return { id: criada.empresa.id, token };
}

/** Token do administrador do LajeCAD (o servidor dos testes sobe com este login). */
export async function tokenAdmin(api: APIRequestContext): Promise<string> {
  return (await json(api.post("/api/auth/login", { data: { email: "suporte@lajecad.com.br", senha: "senha-do-suporte" } }))).token;
}

/** Abre uma página já logada com o token (o app guarda a sessão em localStorage). */
export async function paginaLogada(browser: Browser, token: string, opcoes: BrowserContextOptions): Promise<Page> {
  const contexto = await browser.newContext(opcoes);
  await contexto.addInitScript((t) => localStorage.setItem("lajecad.token", t), token);
  return contexto.newPage();
}

/** Largura total da página: maior que a tela significa rolagem lateral. */
export const larguraDaPagina = (p: Page) => p.evaluate(() => document.documentElement.scrollWidth);

/** O conversor de DWG está disponível para o servidor dos testes? (no PATH ou compilado em tools/dwg2dxf) */
export function temConversorDwg(): boolean {
  const nomes = process.platform === "win32" ? ["lajecad-dwg2dxf.exe"] : ["lajecad-dwg2dxf"];
  const pastas = [resolve(import.meta.dirname, "../../tools/dwg2dxf/target/release"), ...(process.env.PATH ?? "").split(delimiter)];
  return pastas.some((p) => nomes.some((n) => existsSync(join(p, n))));
}
