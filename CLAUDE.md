# LajeCAD

SaaS para fábricas de laje treliçada: orçamento (rápido ou pela planta DXF), projeto/ordem de fabricação (OF),
logística de entrega e painel de gestão. Várias fábricas no mesmo sistema. Detalhes de uso e deploy no README.

- `backend/`: FastAPI + SQLAlchemy 2 + Alembic (migrações rodam sozinhas na inicialização); PostgreSQL em produção,
  SQLite no desenvolvimento e nos testes.
- `frontend/`: React 18 + TypeScript + Vite, CSS próprio em `src/styles.css` (tokens em `:root`, tema escuro).
- Deploy: uma imagem Docker (Easypanel), porta interna 8000 (variável `PORT`).

## Regras

- **Todo bug corrigido ganha um teste de regressão**, no mesmo commit da correção:
  - backend: `backend/tests` (pytest);
  - telas: `frontend/e2e/regressao.spec.ts` (Playwright), com um comentário `// bug: ...` dizendo o que quebrava.
  - Confirme que o teste falha sem a correção antes de dar por pronto.
- Toda consulta filtra pela `empresa_id` da sessão; nunca confie em id de fábrica vindo da tela.
- Mudou `models.py`: nova migração em `backend/app/migrations/versions` (e `alembic check` limpo).
- Código, textos da interface e mensagens de commit em português.
- Não usar engenharia reversa do PumaWin (software proprietário): só os relatórios dele como validação.
- Não colocar dados pessoais reais (CPF, telefones, nascimento) em código, testes ou commits.

- O CI (`.github/workflows/testes.yml`) roda tudo a cada envio; não deixe a `main` vermelha.

## Comandos

```sh
cd backend && .venv/bin/python -m pytest                 # testes do backend (SQLite temporário)
# os testes de DWG só rodam com o lajecad-dwg2dxf no PATH (cargo install --path tools/dwg2dxf); sem ele são pulados
cd frontend && npx tsc --noEmit -p . && npm run build    # tipos e build das telas
cd frontend && npm run test:e2e                          # regressão das telas no navegador
```
