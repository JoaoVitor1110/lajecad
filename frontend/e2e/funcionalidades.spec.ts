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
  await p.getByRole("link", { name: "Editar", exact: true }).click();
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

test("orçamento: escolher cliente cadastrado preenche telefone e liga ao cadastro", async ({ browser, playwright }) => {
  const api = await apiDo(playwright, dono);
  const p = await abrir(browser, dono);
  await p.goto("/orcamentos/rapido");
  await p.locator("#r-cliente").fill("constr");
  const sugestao = p.getByRole("option", { name: /Construtora Silva/ });
  await expect(sugestao).toBeVisible();
  await sugestao.click();
  await expect(p.locator("#r-tel")).toHaveValue("(16) 99812-4410");
  await expect(p.getByText("cliente cadastrado")).toBeVisible();
  await p.getByLabel("Vão de Sala").fill("4");
  await p.getByLabel("Largura de Sala").fill("5");
  for (const n of ["Cozinha", "Quarto"]) await p.getByRole("button", { name: `Remover ${n}` }).click();
  await p.getByRole("button", { name: "Salvar orçamento" }).click();
  await expect(p).toHaveURL(/\/orcamentos\/\d+$/);
  const salvo = await (await api.get(`/api/orcamentos/${p.url().split("/").pop()}`)).json();
  const clientes = await (await api.get("/api/clientes?q=construtora")).json();
  expect(clientes).toHaveLength(1); // não duplicou o cliente
  expect(salvo.cliente_id).toBe(clientes[0].id);
  await api.dispose();
  await p.context().close();
});

test("ficha do cliente: histórico e novo orçamento já preenchido", async ({ browser }) => {
  const p = await abrir(browser, dono);
  await p.goto("/clientes");
  await p.locator("#busca-clientes").fill("marcos");
  await p.getByRole("link", { name: "Marcos Pereira" }).click();
  await expect(p.getByRole("heading", { name: "Marcos Pereira" })).toBeVisible();
  await expect(p.getByRole("link", { name: /^#\d{4}$/ }).first()).toBeVisible(); // orçamento
  await expect(p.getByRole("link", { name: /^P-\d{4}$/ }).first()).toBeVisible(); // projeto
  await p.getByRole("link", { name: "Novo orçamento para este cliente" }).click();
  await expect(p.locator("#r-cliente")).toHaveValue("Marcos Pereira");
  await expect(p.getByText("cliente cadastrado")).toBeVisible();
  await p.context().close();
});

test("login: esqueci minha senha sem e-mail configurado orienta a pedir o link", async ({ browser }) => {
  const contexto = await browser.newContext({ ...COMPUTADOR, baseURL: base });
  const p = await contexto.newPage();
  await p.goto("/login");
  await p.getByRole("button", { name: "Esqueci minha senha" }).click();
  await p.locator("#esqueci-email").fill("alguem@fabrica.com.br");
  await p.getByRole("button", { name: "Enviar link" }).click();
  await expect(p.getByText("O envio de e-mail ainda não está configurado")).toBeVisible();
  await p.getByRole("button", { name: "Voltar para o login" }).click();
  await expect(p.locator("#login-senha")).toBeVisible();
  await contexto.close();
});

test("histórico: mudar a situação aparece no orçamento e na atividade da fábrica", async ({ browser, playwright }) => {
  const api = await apiDo(playwright, dono);
  const o = await orcamentoRapido(api, dono, "Cliente Histórico", "Franca - SP", [["Sala", 4, 5]], false);
  const p = await abrir(browser, dono);
  await p.goto(`/orcamentos/${o.id}`);
  const historico = p.locator(".historico");
  await expect(historico.getByText(/Criou o orçamento #\d{4} para Cliente Histórico/)).toBeVisible();
  await p.locator(".acoes .abas").getByRole("button", { name: "Enviado" }).click();
  await expect(historico.getByText("Mudou a situação: Rascunho → Enviado")).toBeVisible();
  await expect(historico.getByText("Carla Souza").first()).toBeVisible();
  await p.getByRole("link", { name: "Atividade" }).click();
  const linha = p.getByRole("link", { name: "Mudou a situação: Rascunho → Enviado" }).first();
  await expect(linha).toBeVisible();
  await linha.click();
  await expect(p).toHaveURL(new RegExp(`/orcamentos/${o.id}$`));
  await api.dispose();
  await p.context().close();
});

test("atividade da fábrica não aparece para vendedor", async ({ browser, playwright }) => {
  const api = await apiDo(playwright, dono);
  const email = `vendedor-${Date.now()}@teste.com.br`;
  const convite = await (await api.post("/api/usuarios/convites", { data: { nome: "Vendedor", email, papel: "vendedor" } })).json();
  const { token } = await (await api.post("/api/auth/definir-senha", { data: { token: convite.token, senha: "senha-forte-123" } })).json();
  const p = await abrir(browser, token);
  await p.goto("/");
  await expect(p.getByRole("link", { name: "Orçamentos" })).toBeVisible();
  await expect(p.getByRole("link", { name: "Atividade" })).toHaveCount(0);
  await p.goto("/atividade");
  await expect(p).toHaveURL(/\/$/); // sem permissão volta para o painel
  await api.dispose();
  await p.context().close();
});
