// Sobe o backend com um banco SQLite temporário servindo o frontend de dist/ (rode npm run build antes).
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

const porta = process.argv[2] ?? "8765";
const backend = resolve(import.meta.dirname, "../../backend");
const python =
  process.env.LAJECAD_PYTHON ??
  [join(backend, ".venv/bin/python"), join(backend, ".venv/Scripts/python.exe")].find(existsSync) ??
  "python3";
const pasta = mkdtempSync(join(tmpdir(), "lajecad-e2e-"));

const servidor = spawn(python, ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", porta], {
  cwd: backend,
  stdio: "inherit",
  env: {
    ...process.env,
    DATABASE_URL: `sqlite:///${join(pasta, "e2e.db")}`,
    SECRET_KEY: "chave-dos-testes-e2e",
    ADMIN_EMAIL: "suporte@lajecad.com.br",
    ADMIN_PASSWORD: "senha-do-suporte",
    STATIC_DIR: resolve(import.meta.dirname, "../dist"),
    // sem isso o servidor de teste grava cópias do banco dentro do repositório
    BACKUP_AUTOMATICO: "false",
    BACKUP_DIR: join(pasta, "backups"),
  },
});
for (const sinal of ["SIGINT", "SIGTERM"]) process.on(sinal, () => servidor.kill(sinal));
servidor.on("exit", (codigo) => process.exit(codigo ?? 0));
