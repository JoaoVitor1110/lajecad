/**
 * Testes de tela das funcionalidades: o caminho que o usuário faz, do clique ao resultado.
 * (Bugs corrigidos ficam em regressao.spec.ts.)
 */
import { readFileSync } from "node:fs";
import { expect, test, type Browser, type BrowserContextOptions } from "@playwright/test";
import { COMPUTADOR, fabricaComDados, paginaLogada, tokenAdmin } from "./dados";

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
