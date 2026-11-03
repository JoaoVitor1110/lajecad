/**
 * Testes de tela das funcionalidades: o caminho que o usuário faz, do clique ao resultado.
 * (Bugs corrigidos ficam em regressao.spec.ts.)
 */
import { readFileSync } from "node:fs";
import { expect, test, type Browser, type BrowserContextOptions } from "@playwright/test";
import { COMPUTADOR, fabricaComDados, orcamentoPlanta, orcamentoRapido, paginaLogada, tokenAdmin } from "./dados";

let dono = "";
let admin = "";
let base = "";

test.beforeAll(async ({ playwright }, info) => {
  base = info.project.use.baseURL!;
  const api = await playwright.request.newContext({ baseURL: base });
  dono = await fabricaComDados(api);
  admin = await tokenAdmin(api);
  await api.dispose();
});

const abrir = (browser: Browser, token: string, opcoes: BrowserContextOptions = COMPUTADOR) =>
  paginaLogada(browser, token, { ...opcoes, baseURL: base, acceptDownloads: true });

test("admin: fazer backup agora baixa o banco inteiro em .zip", async ({ browser }) => {
  const p = await abrir(browser, admin);
  await p.goto("/admin");
  const secao = p.locator("#backups");
  await expect(secao.getByRole("heading", { name: "Backups do banco" })).toBeVisible();
  const [download] = await Promise.all([
    p.waitForEvent("download"),
    secao.getByRole("button", { name: "Fazer backup agora e baixar" }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/^lajecad-\d{8}-\d{6}\.zip$/);
  const conteudo = readFileSync(await download.path());
  expect(conteudo.subarray(0, 2).toString()).toBe("PK"); // é um zip
  await expect(secao.locator("tbody tr")).not.toHaveCount(0);
  await p.context().close();
});

test("dono de fábrica não vê os backups do banco inteiro", async ({ browser }) => {
  const p = await abrir(browser, dono);
  await p.goto("/admin");
  await expect(p.locator("#backups")).toHaveCount(0);
  await p.context().close();
});

const apiDo = (playwright: any, token: string) =>
  playwright.request.newContext({ baseURL: base, extraHTTPHeaders: { Authorization: `Bearer ${token}` } });

test("editar orçamento rápido: muda a medida, mantém o número", async ({ browser, playwright }) => {
  const api = await apiDo(playwright, dono);
  const o = await orcamentoRapido(api, dono, "Cliente Para Editar", "Franca - SP", [["Sala", 4, 5]], false);
  const antes = await (await api.get(`/api/orcamentos/${o.id}`)).json();
  const p = await abrir(browser, dono);
  await p.goto(`/orcamentos/${o.id}`);
  await p.getByRole("link", { name: "Editar" }).click();
  await expect(p.getByRole("heading", { name: /Editar orçamento #/ })).toBeVisible();
  await expect(p.getByLabel("Vão de Sala")).toHaveValue("4");
  await p.getByLabel("Vão de Sala").fill("5");
  await expect(p.getByText("25,00 m²").first()).toBeVisible();
  await p.getByRole("button", { name: "Salvar alterações" }).click();
  await expect(p).toHaveURL(new RegExp(`/orcamentos/${o.id}$`));
  const depois = await (await api.get(`/api/orcamentos/${o.id}`)).json();
  expect(depois.numero).toBe(antes.numero);
  expect(depois.area_m2).toBe(25);
  expect(depois.total).toBeGreaterThan(antes.total);
  await api.dispose();
  await p.context().close();
});

test("editar orçamento pela planta: reabre a planta com as lajes escolhidas", async ({ browser, playwright }) => {
  const api = await apiDo(playwright, dono);
  const o = await orcamentoPlanta(api, dono, "Cliente Planta", 2);
  const antes = await (await api.get(`/api/orcamentos/${o.id}`)).json();
  const p = await abrir(browser, dono);
  await p.goto(`/orcamentos/${o.id}/editar`);
  await expect(p.getByRole("button", { name: "Salvar alterações" })).toBeEnabled();
  // volta às lajes, marca mais uma: precisa paginar de novo antes de salvar
  await p.locator(".etapas").getByRole("button", { name: /Lajes/ }).click();
  const marcadas = p.locator(".lista-ambientes input[type=checkbox]:checked");
  await expect(marcadas).toHaveCount(2);
  await p.locator(".lista-ambientes input[type=checkbox]:not(:checked)").first().check();
  await expect(p.locator(".etapas").getByRole("button", { name: /Orçamento/ })).toBeDisabled();
  await p.getByRole("button", { name: /Paginar 3 lajes/ }).click();
  await p.getByRole("button", { name: "Ver orçamento" }).click();
  await p.getByRole("button", { name: "Salvar alterações" }).click();
  await expect(p).toHaveURL(new RegExp(`/orcamentos/${o.id}$`));
  const depois = await (await api.get(`/api/orcamentos/${o.id}`)).json();
  expect(depois.numero).toBe(antes.numero);
  expect(depois.dados.paginacao.paineis).toHaveLength(3);
  expect(depois.area_m2).toBeGreaterThan(antes.area_m2);
  await api.dispose();
  await p.context().close();
});

test("editar mantém os preços do orçamento e oferece os preços atuais", async ({ browser, playwright }) => {
  const api = await apiDo(playwright, dono);
  const o = await orcamentoRapido(api, dono, "Cliente Preço", "Franca - SP", [["Sala", 4, 5]], false);
  const antes = await (await api.get(`/api/orcamentos/${o.id}`)).json();
  const sistema = antes.dados.sistemas[0];
  const { id, ...resto } = sistema;
  await api.put(`/api/sistemas/${id}`, { data: { ...resto, preco_vigota_m: sistema.preco_vigota_m * 2 } });
  const p = await abrir(browser, dono);
  await p.goto(`/orcamentos/${o.id}/editar`);
  await expect(p.getByText("Os preços da fábrica mudaram")).toBeVisible();
  await p.getByRole("button", { name: "Usar preços atuais" }).click();
  await expect(p.getByText("Os preços da fábrica mudaram")).toHaveCount(0);
  await p.getByRole("button", { name: "Salvar alterações" }).click();
  await expect(p).toHaveURL(new RegExp(`/orcamentos/${o.id}$`));
  const depois = await (await api.get(`/api/orcamentos/${o.id}`)).json();
  expect(depois.total).toBeGreaterThan(antes.total);
  await api.put(`/api/sistemas/${id}`, { data: resto });
  await api.dispose();
  await p.context().close();
});
