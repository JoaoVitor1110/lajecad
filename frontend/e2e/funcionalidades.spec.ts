/**
 * Testes de tela das funcionalidades: o caminho que o usuário faz, do clique ao resultado.
 * (Bugs corrigidos ficam em regressao.spec.ts.)
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test, type Browser, type BrowserContextOptions } from "@playwright/test";
import { COMPUTADOR, fabricaComDados, fabricaVazia, orcamentoPlanta, orcamentoRapido, paginaLogada, temConversorDwg, tokenAdmin } from "./dados";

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

test("orçamento personalizável: perguntas do catálogo e item avulso entram nos itens e no total", async ({ browser, playwright }) => {
  const api = await apiDo(playwright, dono);
  const p = await abrir(browser, dono);
  await p.goto("/orcamentos/rapido");
  await p.locator("#r-cliente").fill("Cliente Adicionais");
  await p.getByLabel("Vão de Sala").fill("4");
  await p.getByLabel("Largura de Sala").fill("5");
  for (const n of ["Cozinha", "Quarto"]) await p.getByRole("button", { name: `Remover ${n}` }).click();
  await expect(p.getByRole("checkbox", { name: "Vai ter viga de sustentação?" })).toBeVisible();

  await p.getByRole("checkbox", { name: "Vai ter viga de sustentação?" }).check();
  await p.getByLabel("Quantidade de Viga de sustentação (concreto armado)").fill("6");
  await p.getByRole("checkbox", { name: "Incluir a montagem da laje?" }).check();
  await expect(p.getByLabel("Quantidade de Montagem da laje (mão de obra)")).toHaveValue("20");
  // a montagem acompanha a área: o cômodo cresce, a quantidade também
  await p.getByLabel("Vão de Sala").fill("5");
  await expect(p.getByLabel("Quantidade de Montagem da laje (mão de obra)")).toHaveValue("25");
  await p.getByRole("button", { name: "+ Item avulso" }).click();
  await p.getByLabel("Descrição do item avulso").fill("Ferro 10 mm");
  await p.getByLabel("Quantidade do item avulso").fill("10");
  await p.getByLabel("Preço do item avulso").fill("4.5");
  const itens = p.locator(".grade-orcamento .tabela").first();
  await expect(itens.getByText("Viga de sustentação (concreto armado)")).toBeVisible();
  await expect(itens.getByText("Ferro 10 mm")).toBeVisible();

  await p.getByRole("button", { name: "Salvar orçamento" }).click();
  await expect(p).toHaveURL(/\/orcamentos\/\d+$/);
  const o = await (await api.get(`/api/orcamentos/${p.url().split("/").pop()}`)).json();
  const por = Object.fromEntries(o.dados.itens.map((i: any) => [i.descricao, i]));
  expect(por["Viga de sustentação (concreto armado)"]).toMatchObject({ quantidade: 6, unidade: "m", total: 570 });
  expect(por["Montagem da laje (mão de obra)"]).toMatchObject({ quantidade: 25, total: 450 });
  expect(por["Ferro 10 mm"]).toMatchObject({ quantidade: 10, total: 45 });
  const somaItens = o.dados.itens.reduce((s: number, i: any) => s + i.total, 0);
  expect(o.dados.subtotal).toBeCloseTo(somaItens, 2);
  // a proposta impressa mostra os adicionais
  await expect(p.locator(".proposta").getByText("Viga de sustentação (concreto armado)")).toBeVisible();
  await api.dispose();
  await p.context().close();
});

test("configurações: item novo no catálogo aparece como pergunta no orçamento", async ({ browser }) => {
  const p = await abrir(browser, dono);
  await p.goto("/configuracoes");
  const bloco = p.locator("#adicionais");
  await bloco.getByRole("button", { name: "Adicionar item" }).click();
  const linha = bloco.locator("tbody tr").last();
  await linha.getByLabel("Nome do item").fill("Impermeabilização");
  await linha.getByLabel("Pergunta").fill("Vai impermeabilizar a laje?");
  await linha.getByLabel("Preço").fill("12");
  await p.getByRole("button", { name: "Salvar configurações" }).click();
  await expect(p.getByText("Configurações salvas.")).toBeVisible();
  await p.goto("/orcamentos/rapido");
  await p.getByLabel("Vão de Sala").fill("4");
  await p.getByLabel("Largura de Sala").fill("5");
  await expect(p.getByRole("checkbox", { name: "Vai impermeabilizar a laje?" })).toBeVisible();
  await p.context().close();
});

test("orçamento pela planta em DWG: envia o arquivo, acha os ambientes e salva", async ({ browser, playwright }) => {
  test.skip(!temConversorDwg(), "conversor de DWG não compilado (cargo build --release em tools/dwg2dxf)");
  const api = await apiDo(playwright, dono);
  const p = await abrir(browser, dono);
  await p.goto("/orcamentos/novo");
  await p.locator("#cli-nome").fill("Cliente DWG");
  await p.getByRole("button", { name: "Continuar" }).click();
  await p.setInputFiles("#arquivo-dxf", resolve(import.meta.dirname, "../../backend/tests/fixtures/casa_exemplo.dwg"));
  await expect(p.getByText("5 ambientes encontrados")).toBeVisible({ timeout: 30_000 });
  await p.getByRole("button", { name: "Continuar" }).click();
  const lista = p.locator(".lista-ambientes");
  for (const nome of ["SALA", "COZINHA", "BANHEIRO", "QUARTO 1", "QUARTO 2"]) await expect(lista.getByText(nome, { exact: true })).toBeVisible();
  await p.getByRole("button", { name: "Marcar todos" }).click();
  await p.getByRole("button", { name: /Paginar 5 lajes/ }).click();
  await p.getByRole("button", { name: "Ver orçamento" }).click();
  await p.getByRole("button", { name: "Salvar orçamento" }).click();
  await expect(p).toHaveURL(/\/orcamentos\/\d+$/);
  const o = await (await api.get(`/api/orcamentos/${p.url().split("/").pop()}`)).json();
  expect(o.dados.tipo).toBe("planta");
  expect(o.dados.planta.ambientes).toHaveLength(5);
  expect(o.area_m2).toBeGreaterThan(90);
  await expect(p.locator(".proposta .planta svg")).toBeVisible(); // a proposta desenha a planta
  await api.dispose();
  await p.context().close();
});

test("assinatura: teste vencido deixa só leitura, avisa e leva à tela de assinar; o suporte devolve dias", async ({ browser, playwright }) => {
  const api = await playwright.request.newContext({ baseURL: base });
  const { id, token } = await fabricaVazia(api, "Lajes Sem Pagar");
  const ontem = new Date(Date.now() - 86400000).toISOString().slice(0, 10);
  const comoAdmin = { headers: { Authorization: `Bearer ${admin}` } };
  expect((await api.patch(`/api/admin/empresas/${id}`, { ...comoAdmin, data: { assinatura: "teste", teste_ate: ontem } })).ok()).toBe(true);

  const p = await abrir(browser, token);
  await p.goto("/orcamentos");
  const faixa = p.locator(".faixa-assinatura");
  await expect(faixa).toContainText("Modo só leitura");
  await expect(faixa).toContainText("teste grátis acabou");
  await faixa.getByRole("link", { name: "Ver assinatura" }).click();
  await expect(p).toHaveURL(/\/assinatura$/);
  await expect(p.getByRole("heading", { name: "Teste grátis encerrado" })).toBeVisible();
  await expect(p.locator(".plano-cartao")).toHaveCount(3);
  await expect(p.locator(".plano-cartao").first()).toContainText("R$ 600,00");
  // o servidor dos testes não tem chave do Asaas: a tela explica em vez de mostrar um formulário que falharia
  await expect(p.getByText("O pagamento on-line ainda não está ligado")).toBeVisible();
  // salvar um orçamento é recusado com a mensagem da assinatura
  expect((await api.post("/api/orcamentos", { headers: { Authorization: `Bearer ${token}` }, data: { cliente: "X", dados: {} } })).status()).toBe(402);

  // o suporte dá mais 7 dias e a faixa some
  const a = await abrir(browser, admin);
  await a.goto("/admin");
  const linha = a.locator("tr", { hasText: "Lajes Sem Pagar" });
  await expect(linha.locator(".selo.assinatura-teste")).toBeVisible();
  await expect(linha).toContainText("só leitura");
  await linha.getByRole("button", { name: "+7 dias de teste" }).click();
  await expect(linha).not.toContainText("só leitura");
  await p.goto("/orcamentos");
  await expect(p.getByRole("heading", { name: "Orçamentos" })).toBeVisible();
  await expect(p.locator(".faixa-assinatura")).toHaveCount(0);
  await a.context().close();
  await p.context().close();
  await api.dispose();
});

test("assinatura: só o dono vê o menu Assinatura", async ({ browser, playwright }) => {
  const api = await playwright.request.newContext({ baseURL: base, extraHTTPHeaders: { Authorization: `Bearer ${dono}` } });
  const convite = await (await api.post("/api/usuarios/convites", { data: { nome: "Gerente Gil", email: `gerente-${Date.now()}@teste.com.br`, papel: "gerente" } })).json();
  const { token } = await (await api.post("/api/auth/definir-senha", { data: { token: convite.token, senha: "senha-forte-123" } })).json();
  const d = await abrir(browser, dono);
  await d.goto("/");
  await expect(d.locator("nav").getByRole("link", { name: "Assinatura" })).toBeVisible();
  const g = await abrir(browser, token);
  await g.goto("/");
  await expect(g.locator("nav").getByRole("link", { name: "Configurações" })).toBeVisible();
  await expect(g.locator("nav").getByRole("link", { name: "Assinatura" })).toHaveCount(0);
  await g.goto("/assinatura");
  await expect(g).toHaveURL(/\/$/);
  await d.context().close();
  await g.context().close();
  await api.dispose();
});
