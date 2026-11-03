# LajeCAD

Do projeto do arquiteto ao orçamento da laje treliçada: a fábrica envia o DXF da planta, o sistema encontra os
ambientes, pagina as vigotas no sentido do menor vão, calcula os quantitativos e gera a proposta.

![Paginação](docs/telas/4-paginacao.png)

## O que o MVP faz

- **Várias fábricas no mesmo sistema**, cada uma com seus usuários, preços e orçamentos, totalmente separados
- **Usuários com papéis** (dono, gerente, vendedor, visualizador), convite por link e troca de senha
- **Área do administrador** para criar fábricas, mudar plano, suspender e acessar uma fábrica para dar suporte
- **Orçamento rápido:** sem planta; o vendedor digita os cômodos (vão × largura) e o preço sai na hora, com a mesma
  paginação e tabela de produção
- **Projetos (ordens de fabricação):** emitidos a partir do orçamento aprovado, inteiro ou por partes, com o saldo de m²
  que falta emitir; situação de produção (emitido, em produção, produzido, entregue, cancelado)
- **Logística:** fila dos projetos sem entrega, agenda por dia e período, um ou vários projetos no mesmo caminhão,
  veículo, motorista e ajudantes, endereço com busca de CEP, peso da carga calculado (vigotas, blocos, tela e escoras)
  contra a capacidade do veículo, aviso de veículo ou motorista já escalado no mesmo período, romaneio com logo para
  imprimir (conferência na carga e na obra, assinatura de recebimento) e baixa da entrega com quem recebeu
- **Logo da fábrica** no cabeçalho da proposta e do projeto; impressão só do orçamento, só do projeto ou dos dois juntos
- **Importação de DWG e DXF:** o DWG (AutoCAD R14 ao 2018) é convertido no servidor pelo `tools/dwg2dxf`, feito
  sobre o acadrust, o mesmo leitor de DWG do cadcraft;
  lê linhas, polilinhas, arcos e blocos; detecta a unidade (mm, cm ou m, ignorando o cabeçalho em polegadas que vem
  de modelo); encontra os ambientes fechados e o nome de cada um pelo texto da planta; ignora a geometria de camadas
  de cota, texto, móveis, telhas, piso e carimbo; ambiente com móvel ou louça desenhado dentro mantém a área inteira
- **Seleção das lajes** clicando na planta, com sistema e direção das vigotas por ambiente
- **Paginação automática:** vigotas no menor vão, intereixo do sistema, apoio nas bordas, comprimento arredondado para
  produção; funciona em ambientes em L
- **Quantitativos:** vigotas (m e un), blocos de enchimento, concreto da capa, tela soldada, escoras
- **Avisos:** vão acima do máximo do sistema e necessidade de nervura de travamento
- **Orçamento:** itens com os preços da fábrica, frete por km, margem e desconto, preço por m²
- **Proposta** pronta para imprimir ou salvar em PDF, com a planta paginada e a tabela de produção
- **Cadastros:** sistemas de laje (tabela técnica e preços) e configurações da fábrica
- **Tela inicial (gestão + técnico):** atalhos, vendido e orçado com comparação ao período anterior, conversão,
  ticket médio e preço por m²; gráfico orçado × vendido; propostas paradas com botão de WhatsApp; conversão por
  vendedor; sistemas mais vendidos; vigotas a produzir dos aprovados; próximas entregas; avisos técnicos e últimos
  projetos

Os preços e parâmetros iniciais são **exemplos**. Cada fábrica ajusta os seus em *Sistemas & preços* e *Configurações*.

## Stack

| Parte | Tecnologia |
|---|---|
| Backend | Python 3.12, FastAPI, ezdxf (DXF), Shapely (geometria) |
| Banco | PostgreSQL com migrações Alembic (SQLite automático em desenvolvimento) |
| Senhas | Argon2id; sessões com JWT que expiram e caem ao trocar a senha |
| Frontend | React 18 + TypeScript + Vite |
| Deploy | Uma imagem Docker: o FastAPI serve a API em `/api` e as telas |

```
backend/app/
  dxf_import.py    leitura do DXF e detecção dos ambientes
  paginacao.py     distribuição das vigotas e quantitativos
  resumo.py        resumo de cada orçamento (sistemas, m², vigotas, avisos) usado pela tela inicial
  auth.py          senhas, sessões, papéis e permissões
  contas.py        convites, links de senha e limite de usuários por plano
  migrations/      migrações do banco (Alembic), aplicadas sozinhas ao iniciar
  routers/         rotas da API (auth, projeto, cadastros, orcamentos, projetos, painel, empresa, usuarios, admin)
  seed.py          dados de exemplo de cada fábrica nova e criação do administrador
frontend/src/
  pages/           telas (NovoOrcamento é o assistente principal)
  components/      PlantaSVG (planta com zoom), Layout e LinkGerado (convites)
  lib/sessao.tsx   usuário logado, fábrica atual e permissões
  lib/orcamento.ts cálculo dos itens e do total
```

## Fábricas, usuários e papéis

Tudo fica no PostgreSQL. Cada fábrica é uma **empresa**; sistemas de laje, configurações e orçamentos têm `empresa_id`,
e toda consulta filtra pela fábrica do usuário logado. A fábrica vem da sessão, nunca de um parâmetro da tela.

| Papel | Pode |
|---|---|
| **Dono** | Tudo, inclusive emitir projetos e convidar e desativar usuários |
| **Gerente** | Orçamentos, emissão de projetos, logística, preços e configurações |
| **Vendedor** | Criar, enviar e mudar o status de orçamentos |
| **Visualizador** | Só consultar |

| Plano | Usuários ativos | Projetos por mês |
|---|---|---|
| Básico | até 2 | 20 |
| Profissional | até 5 | 80 |
| Fábrica | sem limite | sem limite |

Os limites ficam em `backend/app/auth.py` (`LIMITE_USUARIOS` e `LIMITE_PROJETOS_MES`).

- **Administrador do LajeCAD (você):** criado na primeira inicialização com `ADMIN_EMAIL` e `ADMIN_PASSWORD`. Entra em
  *Empresas (admin)*, cria fábricas, muda plano, suspende e usa **Acessar** para entrar numa fábrica como suporte.
- **Convites:** ao criar uma fábrica (ou ao convidar alguém em *Usuários*) o sistema gera um link de uso único, que vale
  7 dias. Copie e mande por WhatsApp ou e-mail. A pessoa abre o link, cria a senha e já entra.
- **Esqueceu a senha:** o dono gera um *Link de nova senha* em *Usuários* (vale 48 horas). Para o administrador,
  `RESET_ADMIN_PASSWORD=true` volta a senha para a de `ADMIN_PASSWORD` na próxima inicialização.
- **Cadastro aberto (opcional):** com `PERMITIR_CADASTRO=true`, a tela de login mostra *Criar conta* e qualquer fábrica
  se cadastra sozinha no plano Básico.
- **Segurança:** senhas guardadas só como hash Argon2id; trocar a senha ou desativar o usuário derruba as sessões abertas;
  8 senhas erradas seguidas bloqueiam o e-mail por 15 minutos; fábrica suspensa perde o acesso na hora.

## Publicar no Easypanel

1. **Banco:** no projeto, clique em **+ Serviço › Postgres**, nome `db`. Depois de criado, copie a
   **URL de conexão interna** (algo como `postgres://postgres:SENHA@PROJETO_db:5432/PROJETO`).
2. **Aplicativo:** **+ Serviço › Aplicativo**, nome `app`.
   - **Fonte:** GitHub, este repositório, branch `main`.
   - **Build:** Dockerfile (caminho `Dockerfile`).
   - **Ambiente:**
     ```
     DATABASE_URL=<URL de conexão interna do passo 1>
     SECRET_KEY=<texto longo e aleatório>
     ADMIN_EMAIL=voce@suaempresa.com.br
     ADMIN_NOME=Seu nome
     ADMIN_PASSWORD=<senha forte>
     ```
     Opcionais: `PERMITIR_CADASTRO=true` (cadastro aberto), `RESET_ADMIN_PASSWORD=true` (recuperar a senha do admin).
   - **Domínios:** adicione um domínio apontando para a **porta 8000**. O Easypanel emite o HTTPS sozinho.
     Essa é a porta *dentro* do contêiner: outros apps na mesma VPS podem usar 8000 também, sem conflito. Para usar
     outra porta, crie a variável `PORT` (ex.: `PORT=8010`) e aponte o domínio para ela. Não publique a porta em
     *Avançado › Portas*: isso ocupa a porta da VPS e derruba quem já estiver usando.
   - Clique em **Implantar**.
3. Abra o domínio e entre com o e-mail e a senha do passo 2. Você cai em *Empresas*: crie a primeira fábrica e mande o
   link de convite para o dono.
4. **Volume dos backups:** no serviço `app`, em **Avançado › Montagens**, adicione um **Volume** com caminho de montagem
   `/app/backups`. Sem ele, as cópias diárias somem a cada deploy.
5. **Backup fora da VPS:** veja [Backup e restauração](#backup-e-restauração). Faça antes do primeiro cliente.

As migrações do banco rodam sozinhas a cada inicialização. Quem já tinha implantado a versão de uma fábrica só não
perde nada: os dados antigos passam para a empresa *Minha fábrica*, que você acessa por *Empresas* para convidar o dono.

Para gerar o `SECRET_KEY`: `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Trocar essa chave encerra
todas as sessões. **Com o PostgreSQL o app não sobe** se o `SECRET_KEY` estiver vazio, com o valor padrão ou com menos de
32 caracteres, ou se o `ADMIN_PASSWORD` for `admin` ou tiver menos de 8: o log do serviço mostra o que ajustar. Para rodar
no computador com as senhas de exemplo, o `docker-compose.yml` usa `MODO_DESENVOLVIMENTO=true` (nunca em produção).

**Segurança da VPS:** o painel do Easypanel também deve ficar atrás de um domínio com HTTPS e senha forte, em vez de
`http://IP:3000`.

## E-mail (convites e nova senha)

Sem configuração, convites e links de nova senha aparecem na tela para copiar e mandar por WhatsApp. Com SMTP, saem
por e-mail sozinhos (o link continua aparecendo na tela, caso o e-mail não chegue) e o login ganha **Esqueci minha
senha**. Variáveis do serviço `app` no Easypanel:

```
SMTP_HOST=smtp.seuprovedor.com      # Brevo, Amazon SES, Zoho, Gmail (senha de app), Outlook...
SMTP_PORT=587                       # 587 com STARTTLS; 465 com SSL
SMTP_USUARIO=usuario-do-smtp
SMTP_SENHA=senha-do-smtp
SMTP_REMETENTE=LajeCAD <nao-responda@seudominio.com.br>
APP_URL=https://lajecad.seudominio.com.br   # endereço usado nos links dos e-mails
```

O *Esqueci minha senha* só funciona com `APP_URL` preenchido: sem ele o link usaria o endereço pelo qual o pedido chegou, que quem pede pode forjar (o e-mail da vítima apontaria para outro site, levando o link junto). Ele responde sempre igual (não revela quais e-mails têm cadastro) e aceita até 3 pedidos por
e-mail e 20 por endereço de rede por hora. Para não cair no spam, configure SPF e DKIM do domínio do remetente no
provedor de e-mail.

## Assinatura (Asaas)

Fábrica nova (pelo admin ou pelo cadastro) ganha **14 dias de teste grátis**. Depois disso o dono assina em
**Cadastros → Assinatura**: escolhe o plano, informa CPF/CNPJ e a forma de pagamento (Pix, boleto, cartão ou
"escolher na fatura"). Quem assina durante o teste só paga no fim dele. A cobrança é mensal, pelo Asaas, sem fidelidade.

| Plano | Mensalidade | Usuários | Projetos (OF) por mês |
|---|---|---|---|
| Básico | R$ 600 | 2 | 20 |
| Profissional | R$ 1.200 | 5 | 80 |
| Fábrica | R$ 2.000 | sem limite | sem limite |

- **Atraso:** o sistema segue funcionando por `ASSINATURA_TOLERANCIA_DIAS` (10) depois do vencimento, com aviso no topo.
- **Bloqueio = só leitura:** teste vencido, atraso além da tolerância ou cancelamento depois do período pago. A fábrica
  vê tudo e imprime, mas não cria nem altera nada (a API responde 402) até pagar. Libera sozinho quando o Asaas avisa.
- **Cancelar:** o acesso continua até o fim do mês já pago (no teste, até o fim do teste).
- **Suporte (admin):** vê a situação e a receita mensal em Empresas, dá mais 7 dias de teste ou isenta a fábrica
  (cliente fundador, cortesia). Fábricas que já existiam antes da cobrança ficaram isentas. O suporte nunca é bloqueado.

Configuração no Easypanel:

```env
ASAAS_API_KEY=$aact_...              # Asaas → Integrações → Chave de API
ASAAS_AMBIENTE=producao              # "sandbox" (padrão) usa api-sandbox.asaas.com para testar
ASAAS_WEBHOOK_TOKEN=um-token-longo   # qualquer texto longo e aleatório; o mesmo vai no Asaas
ASSINATURA_TESTE_DIAS=14
ASSINATURA_TOLERANCIA_DIAS=10
```

No Asaas, em **Integrações → Webhooks**, crie um webhook com a URL `https://SEU_DOMINIO/api/assinatura/webhook`,
o mesmo token em "Token de autenticação", e marque os eventos de **cobranças** (pagamento confirmado, recebido,
vencido) e de **assinaturas** (removida/inativada). Sem `ASAAS_WEBHOOK_TOKEN` o webhook recusa tudo.
Sem `ASAAS_API_KEY` a tela de assinatura mostra os planos e pede para falar com o suporte.

## Backup e restauração

São três camadas, porque cada uma protege de uma coisa:

1. **Cópia diária automática** (o próprio LajeCAD): todo dia grava um `.zip` com o banco inteiro em `/app/backups` e
   guarda os últimos 14 (`BACKUP_DIAS`). Protege de exclusão por engano e de atualização que dê errado, mas fica na
   mesma VPS.
2. **Baixar uma cópia:** em *Empresas (admin) › Backups do banco*, **Fazer backup agora e baixar**. Guarde fora do
   servidor (Google Drive, por exemplo) de vez em quando, e sempre antes de mexer na VPS.
3. **Backup do Easypanel para fora da VPS** (protege da perda do disco): em **Configurações › Servidor › Storage
   Providers**, cadastre um armazenamento compatível com S3 (AWS S3, Backblaze B2, Cloudflare R2), com permissão de
   listar, ler, gravar e apagar. Depois, no serviço `db`, em **Backups**, escolha esse destino, um caminho só dele (ex.:
   `lajecad/db`) e a frequência diária. Documentação: [backups de banco](https://easypanel.io/docs/database-backups) e
   [S3](https://easypanel.io/docs/storage-providers/s3).

**Restaurar uma cópia do LajeCAD** (o `.zip` das camadas 1 e 2), pelo console do serviço `app` no Easypanel:

```sh
python -m app.backup restaurar /app/backups/lajecad-AAAAMMDD-HHMMSS.zip                        # banco vazio
python -m app.backup restaurar /app/backups/lajecad-AAAAMMDD-HHMMSS.zip --apagar-dados-atuais  # troca o que existe
```

A restauração recria o banco na versão em que a cópia foi feita, carrega os dados e atualiza para a versão atual. Para
gerar uma cópia pelo console: `python -m app.backup exportar /app/backups/manual.zip`. O arquivo tem uma tabela por
arquivo, uma linha JSON por registro, então também dá para abrir e conferir.

## Capacidade

Medido no PostgreSQL com uma planta real (DWG de sobrado com térreo, superior, cobertura, cortes e carimbo):

- Um orçamento pela planta guarda ~440 KB de desenho; o PostgreSQL comprime e cada orçamento + projeto ocupa ~210 KB.
- 100 orçamentos pela planta + 100 projetos + 50 entregas: **21 MB no banco e 8,5 MB por backup diário**.
- Listas, painel e logística respondem entre 15 e 70 ms com essa carga (antes da correção, 1,3 a 2,3 s), porque não
  leem a planta: ela fica numa coluna própria, carregada só ao abrir o orçamento ou o projeto. O projeto usa a planta
  do orçamento (que não pode ser editado enquanto houver projeto ativo), sem guardar cópia.
- Conta para a VPS de 100 GB: 80 fábricas com 100 projetos pela planta cada dão ~1,7 GB de banco e ~0,7 GB por
  backup; com 14 backups guardados, ~10 GB. Com o backup fora da VPS ligado, dá para baixar `BACKUP_DIAS`.

## Rodar no computador

Com Docker:

```sh
docker compose up --build        # http://localhost:8000  (admin@lajecad.local / admin, área do administrador)
```

Sem Docker, em dois terminais:

```sh
cd backend && python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload          # API em :8000, banco SQLite local

cd frontend && npm install && npm run dev        # telas em http://localhost:5173
```

Para ler DWG sem Docker, instale o Rust e o conversor (no Docker ele já vem na imagem):

```sh
cargo install --path tools/dwg2dxf               # instala o lajecad-dwg2dxf no PATH
```

Testes do backend:

```sh
cd backend && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest                                                       # SQLite temporário
TEST_DATABASE_URL=postgresql://usuario:senha@localhost:5432/banco_vazio .venv/bin/python -m pytest   # PostgreSQL
```

Testes das telas (Playwright, no navegador contra o app de verdade, com um SQLite novo a cada rodada):

```sh
cd frontend && npx playwright install chromium   # só na primeira vez
npm run test:e2e                                 # compila as telas e roda frontend/e2e
```

**Integração contínua:** a cada envio para o GitHub, `.github/workflows/testes.yml` compila o conversor de DWG, roda
os testes do backend no SQLite e no PostgreSQL (com restauração de backup e `alembic check`), os testes de tela e monta
a imagem Docker do Easypanel. Resultado na aba *Actions* do repositório.

**Todo bug corrigido ganha um teste de regressão**: no backend em `backend/tests`, nas telas em
`frontend/e2e/regressao.spec.ts`, com um comentário dizendo o que quebrava. O teste tem que falhar sem a correção.

Nova migração depois de mudar `models.py`: `cd backend && .venv/bin/alembic revision --autogenerate -m "descricao"`,
revise o arquivo gerado em `app/migrations/versions` e faça o commit junto.

## Limites conhecidos do MVP

- **DWG:** a leitura é do acadrust (Rust puro, MPL-2.0, usado sem modificação; o código do LajeCAD não muda de
  licença). Testado do R14 ao 2018 e com plantas reais; arquivo que não converte faz a tela pedir o DXF.
- Numa folha com várias plantas, cortes e fachadas, as faces sem nome (cobertura, cortes, carimbo) também aparecem
  como ambientes, no fim da lista; o usuário escolhe as lajes clicando na planta.
- Ambiente com um lado aberto (garagem, varanda sem parede) não vira face fechada: feche com uma linha no desenho.
- Paredes com **portas abertas** no desenho podem juntar dois ambientes. Fechar o vão com uma linha resolve.
- Convites e links de senha são copiados e enviados à mão; ainda não há envio automático por e-mail.
- O bloqueio de login por senha errada vale por processo; com mais de uma instância do app, cada uma conta separado.
- O cálculo é uma **pré-verificação** pela tabela da fábrica; o projeto final precisa de engenheiro responsável (ART).
- Os arquivos DXF não são guardados; só a geometria lida fica no orçamento.
- O peso da carga usa o kg/m da vigota e o kg do bloco de cada sistema, e o peso da tela e da escora das
  configurações; são valores de exemplo que cada fábrica precisa conferir. Não há roteirização: cada entrega é uma
  viagem.

## Próximas etapas sugeridas

1. Envio de convites e recuperação de senha por e-mail (SMTP)
2. Edição de orçamento salvo e revisões
3. Exportar a paginação em DXF para a fábrica abrir no AutoCAD
4. Envio da proposta por WhatsApp e e-mail
