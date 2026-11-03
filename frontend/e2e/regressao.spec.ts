/**
 * Testes de regressão das telas: cada teste nasceu de um bug encontrado e corrigido.
 * Bug novo nas telas → teste novo aqui, descrevendo o que quebrava.
 */
import { expect, test, type Browser, type BrowserContextOptions } from "@playwright/test";
import { CELULAR, COMPUTADOR, fabricaComDados, larguraDaPagina, orcamentoRapido, paginaLogada } from "./dados";
import { centavos } from "../src/lib/orcamento";

let token = "";
let base = "";

test.beforeAll(async ({ playwright }, info) => {
  base = info.project.use.baseURL!;
  const api = await playwright.request.newContext({ baseURL: base });
  token = await fabricaComDados(api);
  await api.dispose();
});

const abrir = (browser: Browser, opcoes: BrowserContextOptions) => paginaLogada(browser, token, { ...opcoes, baseURL: base });

test("celular: a barra do topo não estica em página curta", async ({ browser }) => {
  // bug: a grade da página dividia a altura da tela entre a barra e o conteúdo, e a barra ficava com 232px
  const p = await abrir(browser, CELULAR);
  await p.goto("/conta");
  await expect(p.locator(".menu-botao")).toBeVisible();
  const altura = await p.locator(".lateral").evaluate((e) => e.getBoundingClientRect().height);
  expect(altura).toBeLessThan(80);
  await p.context().close();
});

test("celular: menu hambúrguer abre, fecha ao navegar, com Esc e tocando fora", async ({ browser }) => {
  const p = await abrir(browser, CELULAR);
  await p.goto("/");
  const menu = p.locator("#menu-principal");
  await expect(menu).toBeHidden();
  await p.locator(".menu-botao").tap();
  await expect(menu).toBeVisible();
  await expect(p.locator(".menu-botao")).toHaveAttribute("aria-expanded", "true");
  await menu.getByRole("link", { name: "Projetos (OF)" }).tap();
  await expect(p).toHaveURL(/\/projetos$/);
  await expect(menu).toBeHidden();
  await p.locator(".menu-botao").tap();
  await p.keyboard.press("Escape");
  await expect(menu).toBeHidden();
  await p.locator(".menu-botao").tap();
  await p.mouse.click(200, 780);
  await expect(menu).toBeHidden();
  await p.context().close();
});

test("painel: a linha do plano não fica colada nos números do bloco Técnico", async ({ browser }) => {
  // bug: a regra genérica de subtítulo do painel (margem negativa) vencia a margem da linha do plano
  const p = await abrir(browser, COMPUTADOR);
  await p.goto("/");
  const cota = p.locator(".cota-linha");
  await expect(cota).toBeVisible();
  const folga = await cota.evaluate((e) => e.getBoundingClientRect().top - e.previousElementSibling!.getBoundingClientRect().bottom);
  expect(folga).toBeGreaterThanOrEqual(10);
  await p.context().close();
});

test("celular: a entrega na agenda mostra número, quando e peso", async ({ browser }) => {
  // bug: no celular a linha da entrega escondia tudo menos o cliente e a situação
  const p = await abrir(browser, CELULAR);
  await p.goto("/logistica");
  const linha = p.locator(".entrega-linha").first();
  for (const parte of [".entrega-num", ".entrega-principal", ".entrega-quando", ".entrega-peso", ".selo"]) {
    await expect(linha.locator(parte)).toBeVisible();
  }
  await p.context().close();
});

test("celular: a faixa de indicadores do painel não deixa célula vazia", async ({ browser }) => {
  // bug: com 4 indicadores em 2 colunas e o primeiro ocupando a linha toda, sobrava um buraco cinza
  const p = await abrir(browser, CELULAR);
  await p.goto("/");
  const faixa = p.locator(".painel-kpis");
  await expect(faixa).toBeVisible();
  const { ocupada, total } = await faixa.evaluate((e) => {
    const area = (r: DOMRect) => r.width * r.height;
    return {
      ocupada: [...e.children].reduce((s, c) => s + area(c.getBoundingClientRect()), 0),
      total: e.clientWidth * e.clientHeight,
    };
  });
  expect(ocupada / total).toBeGreaterThan(0.97);
  await p.context().close();
});

test("celular: as tabelas do painel mostram a situação inteira", async ({ browser }) => {
  // bug: a coluna Situação ficava cortada fora da tela em Próximas entregas e Últimos orçamentos
  const p = await abrir(browser, CELULAR);
  await p.goto("/");
  const selos = p.locator(".painel .tabela .selo");
  await expect(selos.first()).toBeVisible();
  for (const selo of await selos.all()) {
    const direita = await selo.evaluate((e) => e.getBoundingClientRect().right);
    expect(direita).toBeLessThanOrEqual(390);
  }
  await p.context().close();
});

test("celular: nenhuma tela tem rolagem lateral", async ({ browser }) => {
  // bugs: tabelas da proposta, abas e cabeçalho do documento empurravam a página para os lados
  const p = await abrir(browser, CELULAR);
  const rotas = ["/", "/orcamentos", "/clientes", "/orcamentos/rapido", "/orcamentos/novo", "/projetos", "/logistica", "/logistica/frota", "/sistemas", "/configuracoes", "/usuarios", "/assinatura", "/conta"];
  for (const rota of rotas) {
    await p.goto(rota);
    await p.waitForLoadState("networkidle");
    expect(await larguraDaPagina(p), rota).toBeLessThanOrEqual(390);
  }
  // telas com documento: abre o primeiro de cada lista
  for (const [lista, link] of [["/clientes", ".tabela a[href^='/clientes/']"], ["/orcamentos", ".tabela a[href^='/orcamentos/']"], ["/projetos", ".tabela a[href^='/projetos/']"], ["/logistica", ".entrega-linha"]]) {
    await p.goto(lista);
    await p.locator(link).first().click();
    await p.waitForLoadState("networkidle");
    expect(await larguraDaPagina(p), p.url()).toBeLessThanOrEqual(390);
  }
  await p.context().close();
});

test("excluir orçamento pede confirmação antes de apagar", async ({ browser, playwright }) => {
  // bug: "Excluir orçamento" apagava com um clique só, sem perguntar (um toque errado no celular e o orçamento sumia)
  const api = await playwright.request.newContext({ baseURL: base, extraHTTPHeaders: { Authorization: `Bearer ${token}` } });
  const o = await orcamentoRapido(api, token, "Cliente Para Excluir", "Franca - SP", [["Sala", 4, 5]], false);
  const p = await abrir(browser, COMPUTADOR);
  await p.goto(`/orcamentos/${o.id}`);
  await p.getByRole("button", { name: "Excluir orçamento" }).click();
  await expect(p.getByText("Excluir este orçamento?")).toBeVisible();
  expect((await api.get(`/api/orcamentos/${o.id}`)).status()).toBe(200); // ainda existe
  await p.getByRole("button", { name: "Voltar" }).click();
  await expect(p.getByRole("button", { name: "Excluir orçamento" })).toBeVisible();
  await p.getByRole("button", { name: "Excluir orçamento" }).click();
  await p.getByRole("button", { name: "Sim, excluir" }).click();
  await expect(p).toHaveURL(/\/orcamentos$/);
  expect((await api.get(`/api/orcamentos/${o.id}`)).status()).toBe(404);
  await api.dispose();
  await p.context().close();
});

test("cancelar entrega pede confirmação", async ({ browser }) => {
  // bug: as ações que apagam ou cancelam (entrega, projeto, sistema, logo, usuário, fábrica) não pediam confirmação
  const p = await abrir(browser, COMPUTADOR);
  await p.goto("/logistica");
  await p.locator(".entrega-linha").first().click();
  await p.getByRole("button", { name: "Cancelar entrega" }).click();
  await expect(p.getByText("Cancelar esta entrega?")).toBeVisible();
  await p.getByRole("button", { name: "Voltar" }).click();
  await expect(p.locator(".acoes .selo")).toHaveText("Programada");
  await p.context().close();
});

test("dinheiro: arredondamento de centavos é o de caixa (meio centavo sobe)", () => {
  // bug: Math.round(v * 100) / 100 arredondava R$ 1,005 para R$ 1,00 (1,005 × 100 dá 100,4999… em ponto flutuante),
  // e uma linha de 2,5 m × R$ 0,41 saía um centavo a menos
  expect(centavos(1.005)).toBe(1.01);
  expect(centavos(2.5 * 0.41)).toBe(1.03);
  expect(centavos(0.1 + 0.2)).toBe(0.3);
  expect(centavos(1234.565)).toBe(1234.57);
  expect(centavos(-1.005)).toBe(-1.01);
  expect(centavos(19.999)).toBe(20);
  expect(centavos(0)).toBe(0);
});

test("celular: orçamento com adicionais e item avulso não cria rolagem lateral", async ({ browser }) => {
  // bug: a tabela de itens avulsos ficava fora da área com rolagem e alargava a página para 574 px no celular
  const p = await abrir(browser, CELULAR);
  await p.goto("/orcamentos/rapido");
  await p.getByLabel("Vão de Sala").fill("4");
  await p.getByLabel("Largura de Sala").fill("5");
  await p.getByRole("checkbox", { name: "Vai ter viga de sustentação?" }).check();
  await p.getByRole("button", { name: "+ Item avulso" }).click();
  await p.getByLabel("Descrição do item avulso").fill("Ferro 10 mm");
  expect(await larguraDaPagina(p)).toBeLessThanOrEqual(390);
  await p.context().close();
});
