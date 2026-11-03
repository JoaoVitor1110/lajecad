import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

APP_NAME = os.getenv("APP_NAME", "LajeCAD")

# Postgres em produção (ex.: postgresql+psycopg://user:senha@host:5432/db).
# Sem a variável, usa SQLite local para desenvolvimento.
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR.parent / 'dev.db'}")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

SECRET_KEY_PADRAO = "troque-esta-chave-em-producao"
SECRET_KEY = os.getenv("SECRET_KEY", SECRET_KEY_PADRAO)
TOKEN_HOURS = int(os.getenv("TOKEN_HOURS", "12"))


def _sim(nome: str, padrao: str = "false") -> bool:
    return os.getenv(nome, padrao).strip().lower() in ("1", "true", "sim", "yes")


# Super administrador (você): criado na primeira inicialização com estes dados.
# Depois disso a senha é trocada pelo próprio sistema; RESET_ADMIN_PASSWORD=true força a senha da variável.
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@lajecad.local")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin")
ADMIN_NOME = os.getenv("ADMIN_NOME", "Administrador")
RESET_ADMIN_PASSWORD = _sim("RESET_ADMIN_PASSWORD")

# Permite que qualquer fábrica crie a própria conta pela tela de cadastro (plano básico)
PERMITIR_CADASTRO = _sim("PERMITIR_CADASTRO")

CONVITE_DIAS = int(os.getenv("CONVITE_DIAS", "7"))
REDEFINICAO_HORAS = int(os.getenv("REDEFINICAO_HORAS", "48"))

STATIC_DIR = Path(os.getenv("STATIC_DIR", BASE_DIR.parent / "static"))
SAMPLES_DIR = BASE_DIR / "samples"

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "30"))

# cópia diária automática do banco (um .zip por dia, guarda os últimos BACKUP_DIAS); em Docker, monte um volume
BACKUP_DIR = Path(os.getenv("BACKUP_DIR", BASE_DIR.parent / "backups"))
BACKUP_DIAS = int(os.getenv("BACKUP_DIAS", "14"))
BACKUP_AUTOMATICO = _sim("BACKUP_AUTOMATICO", "true")
