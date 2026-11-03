/**
 * Testes de regressão das telas: cada teste nasceu de um bug encontrado e corrigido.
 * Bug novo nas telas → teste novo aqui, descrevendo o que quebrava.
 */
import { expect, test, type Browser, type BrowserContextOptions } from "@playwright/test";
import { CELULAR, COMPUTADOR, fabricaComDados, fabricaVazia, larguraDaPagina, orcamentoPlanta, orcamentoRapido, paginaLogada } from "./dados";
import { centavos, montarItens } from "../src/lib/orcamento";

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

test("orçamento rápido: não salva enquanto o cálculo da medida nova não voltou", async ({ browser }) => {
  // bug: mudando o vão com o mesmo número de cômodos, o Salvar ficava liberado nos 500 ms antes do recálculo
  // (e para sempre se o recálculo falhasse) e gravava as medidas novas com o total das antigas
  const p = await abrir(browser, COMPUTADOR);
  await p.goto("/orcamentos/rapido");
  await p.locator("#r-cliente").fill("Cliente Pressa");
  await p.getByLabel("Vão de Sala").fill("3,5");
  await p.getByLabel("Largura de Sala").fill("5");
  const salvar = p.getByRole("button", { name: /Salvar orçamento/ });
  await expect(salvar).toBeEnabled();
  await p.getByLabel("Vão de Sala").fill("4,5");
  await expect(salvar).toBeDisabled(); // logo depois de digitar, antes do recálculo
  // recálculo que falha: continua sem deixar salvar
  await p.route("**/api/projeto/paginar", (r) => r.fulfill({ status: 500, body: "{}" }));
  await p.getByLabel("Largura de Sala").fill("6");
  await expect(p.locator(".bloco-erro")).toBeVisible();
  await expect(salvar).toBeDisabled();
  await p.unroute("**/api/projeto/paginar");
  await p.getByLabel("Largura de Sala").fill("5");
  await expect(salvar).toBeEnabled();
  await salvar.click();
  await expect(p).toHaveURL(/\/orcamentos\/\d+$/);
  const id = p.url().split("/").pop();
  const o = await (await p.request.get(`/api/orcamentos/${id}`, { headers: { Authorization: `Bearer ${token}` } })).json();
  const painel = o.dados.paginacao.paineis[0];
  expect(o.dados.comodos[0].vao_m).toBe(4.5);
  expect(Math.max(...painel.pontos.map((pt: number[]) => pt[1]))).toBe(4.5); // a paginação salva é a do vão novo
  await p.context().close();
});

test("editar orçamento rápido sem mexer não muda o total quando a regra de cálculo mudou", async ({ browser, playwright }) => {
  // bug: abrir para editar recalculava a paginação com o apoio/arredondamento atuais da fábrica, e só salvar
  // (sem mexer em nada) mudava quantidades e total, sem aviso
  const api = await playwright.request.newContext({ baseURL: base });
  const f = await fabricaVazia(api, "Lajes Regra Nova");
  const h = { Authorization: `Bearer ${f.token}` };
  const o = await orcamentoRapido(api, f.token, "Cliente Antigo", "Franca - SP", [["Sala", 4, 5]], false);
  const antes = await (await api.get(`/api/orcamentos/${o.id}`, { headers: h })).json();
  const cfg = await (await api.get("/api/configuracao", { headers: h })).json();
  expect((await api.put("/api/configuracao", { headers: h, data: { ...cfg, calculo: { ...cfg.calculo, apoio_m: 0.2 } } })).ok()).toBe(true);
  const p = await paginaLogada(browser, f.token, { ...COMPUTADOR, baseURL: base });
  await p.goto(`/orcamentos/${o.id}/editar`);
  const salvar = p.getByRole("button", { name: /Salvar/ });
  await expect(salvar).toBeEnabled();
  await p.waitForTimeout(800); // tempo de um recálculo, se houvesse
  await salvar.click();
  await expect(p).toHaveURL(new RegExp(`/orcamentos/${o.id}$`));
  const depois = await (await api.get(`/api/orcamentos/${o.id}`, { headers: h })).json();
  expect(depois.total).toBe(antes.total);
  expect(depois.dados.paginacao).toEqual(antes.dados.paginacao);
  await p.context().close();
  await api.dispose();
});

test("configurações: erro ao salvar aparece na tela", async ({ browser }) => {
  // bug: "Adicionar item" e salvar sem nome dava 422 e a tela não mostrava nada (nem salvava o resto)
  const p = await abrir(browser, COMPUTADOR);
  await p.goto("/configuracoes");
  await p.getByRole("button", { name: "Adicionar item" }).click();
  await p.getByRole("button", { name: "Salvar configurações" }).click();
  await expect(p.locator(".rodape-acoes .erro")).toContainText("nome"); // perto do botão (e também no topo)
  await expect(p.getByText("Configurações salvas.")).toHaveCount(0);
  await p.context().close();
});

test("sistemas: adicionar sistema não apaga o preço que ainda não foi salvo, e erro aparece", async ({ browser, playwright }) => {
  // bug: "Adicionar"/"Remover" recarregavam a lista e descartavam as edições pendentes; erro ao salvar sumia
  const api = await playwright.request.newContext({ baseURL: base });
  const f = await fabricaVazia(api, "Lajes Preço Pendente");
  const p = await paginaLogada(browser, f.token, { ...COMPUTADOR, baseURL: base });
  await p.goto("/sistemas");
  const preco = p.getByLabel("Vigota (R$/m) de Treliçada H8 · EPS");
  await preco.fill("12.34");
  await p.getByRole("button", { name: "Adicionar sistema" }).click();
  await expect(p.getByLabel("Nome de Novo sistema")).toBeVisible();
  await expect(preco).toHaveValue("12.34");
  await expect(p.getByRole("button", { name: "Salvar alterações" })).toBeEnabled();
  await p.getByLabel("Intereixo (m) de Novo sistema").fill("0");
  await p.getByRole("button", { name: "Salvar alterações" }).click();
  await expect(p.locator(".erro")).toContainText("Intereixo");
  await api.dispose();
  await p.context().close();
});

test("tela que não carrega mostra o erro em vez de ficar em Carregando…", async ({ browser }) => {
  // bug: várias telas não tratavam erro ao carregar e ficavam para sempre em "Carregando…" (ou vazias)
  const p = await abrir(browser, COMPUTADOR);
  await p.route("**/api/configuracao", (r) => r.fulfill({ status: 500, contentType: "application/json", body: '{"detail":"Falha no servidor"}' }));
  await p.goto("/configuracoes");
  await expect(p.getByText("Falha no servidor")).toBeVisible();
  await p.unroute("**/api/configuracao");
  await p.route("**/api/sistemas", (r) => r.fulfill({ status: 500, contentType: "application/json", body: '{"detail":"Falha no servidor"}' }));
  await p.goto("/sistemas");
  await expect(p.getByText("Falha no servidor")).toBeVisible();
  await p.unroute("**/api/sistemas");
  for (const [rota, tela] of [["**/api/usuarios", "/usuarios"], ["**/api/projetos", "/projetos"], ["**/api/entregas", "/logistica"],
    ["**/api/orcamentos", "/orcamentos"], ["**/api/clientes?*", "/clientes"]]) {
    await p.route(rota, (r) => r.fulfill({ status: 500, contentType: "application/json", body: '{"detail":"Falha no servidor"}' }));
    await p.goto(tela);
    await expect(p.getByText("Falha no servidor"), tela).toBeVisible();
    await p.unroute(rota);
  }
  await p.context().close();
});

test("orçamento com dois itens de mesma descrição mostra os dois, sem aviso de chave repetida", async ({ browser, playwright }) => {
  // bug: a tabela de itens usava a descrição como chave do React; dois avulsos iguais geravam chave repetida
  const api = await playwright.request.newContext({ baseURL: base, extraHTTPHeaders: { Authorization: `Bearer ${token}` } });
  const o = await orcamentoRapido(api, token, "Cliente Itens Iguais", "Franca - SP", [["Sala", 4, 5]], false);
  const salvo = await (await api.get(`/api/orcamentos/${o.id}`)).json();
  const extra = { descricao: "Ferro 10 mm", quantidade: 2, unidade: "br", preco: 50, total: 100 };
  const dados = { ...salvo.dados, itens: [...salvo.dados.itens, extra, extra] };
  await api.put(`/api/orcamentos/${o.id}`, { data: { cliente: salvo.cliente, obra: salvo.obra, cidade: salvo.cidade,
    telefone: salvo.telefone, status: salvo.status, area_m2: salvo.area_m2, total: salvo.total + 200, dados } });
  const p = await abrir(browser, COMPUTADOR);
  const avisos: string[] = [];
  p.on("console", (m) => m.text().includes("same key") && avisos.push(m.text()));
  await p.goto(`/orcamentos/${o.id}`);
  await expect(p.locator("td", { hasText: "Ferro 10 mm" })).toHaveCount(2);
  expect(avisos).toEqual([]);
  await api.dispose();
  await p.context().close();
});

test("reprogramar entrega com veículo e ajudante desativados depois mantém os nomes", async ({ browser, playwright }) => {
  // bug: a lista só tinha ativos; o select mostrava "Definir depois" e o ajudante sumia, mas o id antigo era salvo
  const api = await playwright.request.newContext({ baseURL: base });
  const f = await fabricaVazia(api, "Lajes Frota Antiga");
  const h = { Authorization: `Bearer ${f.token}` };
  const o = await orcamentoRapido(api, f.token, "Cliente Frota", "Franca - SP", [["Sala", 4, 5]]);
  const pj = await (await api.post("/api/projetos", { headers: h, data: { orcamento_id: o.id, paineis: ["C1"] } })).json();
  const v = await (await api.post("/api/veiculos", { headers: h, data: { nome: "Caminhão Velho", placa: "ABC1D23", tipo: "Truck", capacidade_kg: 8000 } })).json();
  const a = await (await api.post("/api/equipe", { headers: h, data: { nome: "Ajudante Antigo", funcao: "ajudante" } })).json();
  const e = await (await api.post("/api/entregas", { headers: h, data: { projetos: [pj.id], data: "2030-01-10", periodo: "manha",
    veiculo_id: v.id, ajudantes: [a.id], endereco: { cidade: "Franca - SP" }, contato_nome: "Fulano", contato_telefone: "" } })).json();
  await api.put(`/api/veiculos/${v.id}`, { headers: h, data: { ...v, ativo: false } });
  await api.put(`/api/equipe/${a.id}`, { headers: h, data: { ...a, ativo: false } });
  const p = await paginaLogada(browser, f.token, { ...COMPUTADOR, baseURL: base });
  await p.goto(`/logistica/${e.id}/editar`);
  await expect(p.locator("select").filter({ hasText: "Caminhão Velho" })).toHaveValue(String(v.id));
  await expect(p.getByText("Ajudante Antigo")).toBeVisible();
  await api.dispose();
  await p.context().close();
});

test("orçamento: Qtd × Preço de cada item fecha com o total da linha, e desconto não passa de 100%", () => {
  // bug: a quantidade aparecia arredondada (4,35 m³) mas o total usava a sem arredondar (4,3456 × R$ 450 =
  // R$ 1.955,52 em vez de R$ 1.957,50); e desconto de 150% dava total negativo
  const paginacao = { paineis: [{ sistema_id: 1, resultado: { area_m2: 79.0123, quantitativos: {
    vigotas_ml: 101.237, blocos_un: 187, concreto_m3: 4.3456, tela_paineis: 15, escoras_un: 33 } } }] } as any;
  const sistemas = [{ id: 1, nome: "H12", enchimento: "EPS", preco_vigota_m: 11.37, preco_bloco_un: 7.99 }] as any;
  const config = { precos: { concreto_m3: 450, tela_painel: 85, escora_un: 3.5, frete_km: 6 } } as any;
  const opcoes = { incluir_concreto: true, incluir_tela: true, incluir_escoras: true, distancia_km: 12.345, margem_pct: 0, desconto_pct: 0,
    adicionais: [{ id: "m", descricao: "Montagem", unidade: "m²", preco: 18.33, quantidade: 0, fator: 1.07 }] } as any;
  const r = montarItens(paginacao, sistemas, config, opcoes);
  for (const i of r.itens) expect(i.total, i.descricao).toBe(centavos(i.quantidade * i.preco));
  expect(r.itens.find((i) => i.descricao === "Concreto da capa")!.total).toBe(1957.5);
  expect(montarItens(paginacao, sistemas, config, { ...opcoes, desconto_pct: 150 }).total).toBe(0);
});

test("orçamento: desconto digitado acima de 100% fica em 100%", async ({ browser }) => {
  // bug: o max={100} do campo não vale fora de <form>, e 150% era aceito e salvo
  const p = await abrir(browser, COMPUTADOR);
  await p.goto("/orcamentos/rapido");
  await p.getByLabel("Vão de Sala").fill("4");
  await p.getByLabel("Largura de Sala").fill("5");
  await p.locator("#op-desc").fill("150");
  await expect(p.locator("#op-desc")).toHaveValue("100");
  await p.context().close();
});

test("editar orçamento com adicional cujo item saiu do catálogo: a linha aparece e dá para remover", async ({ browser, playwright }) => {
  // bug: o adicional continuava cobrado no total, mas não aparecia nem como pergunta nem como avulso
  const api = await playwright.request.newContext({ baseURL: base, extraHTTPHeaders: { Authorization: `Bearer ${token}` } });
  const o = await orcamentoRapido(api, token, "Cliente Catálogo Velho", "Franca - SP", [["Sala", 4, 5]], false);
  const salvo = await (await api.get(`/api/orcamentos/${o.id}`)).json();
  const adicional = { id: "cat-antigo", catalogo_id: "item-que-foi-apagado", descricao: "Impermeabilização (item antigo)", unidade: "m²", preco: 10, quantidade: 20 };
  const dados = { ...salvo.dados, opcoes: { ...salvo.dados.opcoes, adicionais: [adicional] } };
  expect((await api.put(`/api/orcamentos/${o.id}`, { data: { cliente: salvo.cliente, obra: salvo.obra, cidade: salvo.cidade,
    telefone: salvo.telefone, status: salvo.status, area_m2: salvo.area_m2, total: salvo.total + 200, dados } })).ok()).toBe(true);
  const p = await abrir(browser, COMPUTADOR);
  await p.goto(`/orcamentos/${o.id}/editar`);
  await expect(p.getByLabel("Descrição do item avulso")).toHaveValue("Impermeabilização (item antigo)");
  await p.getByRole("button", { name: "Remover Impermeabilização (item antigo)" }).click();
  await expect(p.locator(".tabela td", { hasText: "Impermeabilização" })).toHaveCount(0);
  await api.dispose();
  await p.context().close();
});

test("editar orçamento pela planta: não salva com o nome do cliente apagado", async ({ browser, playwright }) => {
  // bug: na edição dava para apagar o cliente na etapa 1, pular para a 5 e salvar com cliente vazio
  const api = await playwright.request.newContext({ baseURL: base });
  const o = await orcamentoPlanta(api, token, "Cliente da Planta", 1);
  const p = await abrir(browser, COMPUTADOR);
  await p.goto(`/orcamentos/${o.id}/editar`);
  await p.locator(".etapas button").first().click();
  await p.locator("#cli-nome").fill("");
  await p.locator(".etapas button").nth(4).click();
  await p.getByRole("button", { name: /Salvar/ }).click();
  await expect(p.locator(".bloco-erro")).toContainText("cliente");
  await expect(p).toHaveURL(/\/editar$/);
  const salvo = await (await api.get(`/api/orcamentos/${o.id}`, { headers: { Authorization: `Bearer ${token}` } })).json();
  expect(salvo.cliente).toBe("Cliente da Planta");
  await api.dispose();
  await p.context().close();
});

test("servidor fora do ar por um instante não desloga ninguém", async ({ browser }) => {
  // bug: qualquer falha em /api/auth/eu (502 durante o deploy, rede caindo) apagava a sessão e mandava para o login
  const p = await abrir(browser, COMPUTADOR);
  await p.route("**/api/auth/eu", (r) => r.fulfill({ status: 502, body: "Bad Gateway" }));
  await p.goto("/orcamentos");
  await expect(p.getByText("Sem conexão com o servidor")).toBeVisible();
  expect(await p.evaluate(() => localStorage.getItem("lajecad.token"))).toBeTruthy(); // a sessão continua guardada
  await expect(p).toHaveURL(/\/orcamentos$/);
  await p.unroute("**/api/auth/eu");
  await p.getByRole("button", { name: "Tentar de novo" }).click();
  await expect(p.getByRole("heading", { name: "Orçamentos" })).toBeVisible();
  await p.context().close();
});

test("busca de clientes: resposta atrasada de uma busca antiga não substitui a nova", async ({ browser }) => {
  // bug: buscar "Silva" e logo depois "Marcos" podia terminar mostrando o resultado de "Silva" (o que chegou por último)
  const p = await abrir(browser, COMPUTADOR);
  await p.route(/\/api\/clientes\?q=Silva/, async (r) => {
    await new Promise((ok) => setTimeout(ok, 1200));
    await r.continue();
  });
  await p.goto("/clientes");
  await p.locator("#busca-clientes").fill("Silva");
  await p.waitForTimeout(400); // a busca de "Silva" já saiu (e vai demorar)
  await p.locator("#busca-clientes").fill("Marcos");
  await expect(p.locator(".tabela tbody tr")).toHaveCount(1);
  await expect(p.locator(".tabela tbody")).toContainText("Marcos Pereira");
  await p.waitForTimeout(1500); // a resposta de "Silva" chega agora
  await expect(p.locator(".tabela tbody")).toContainText("Marcos Pereira");
  await expect(p.locator(".tabela tbody")).not.toContainText("Silva");
  await p.context().close();
});

test("campo cliente: apagar o nome não traz de volta sugestões antigas", async ({ browser }) => {
  // bug: com o campo vazio a busca em andamento não era descartada e as sugestões velhas reapareciam
  const p = await abrir(browser, COMPUTADOR);
  await p.route(/\/api\/clientes\?q=Mar/, async (r) => {
    await new Promise((ok) => setTimeout(ok, 1000));
    await r.continue();
  });
  await p.goto("/orcamentos/rapido");
  await p.locator("#r-cliente").fill("Mar");
  await p.waitForTimeout(400);
  await p.locator("#r-cliente").fill("");
  await p.waitForTimeout(1300);
  await expect(p.locator(".campo-cliente-lista")).toHaveCount(0);
  await p.context().close();
});
