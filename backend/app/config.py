import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

APP_NAME = os.getenv("APP_NAME", "LajeFlow")

# Postgres em produção (ex.: postgresql+psycopg://user:senha@host:5432/db).
# Sem a variável, usa SQLite local para desenvolvimento.
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR.parent / 'dev.db'}")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

SECRET_KEY = os.getenv("SECRET_KEY", "troque-esta-chave-em-producao")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@lajeflow.local")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin")
TOKEN_HOURS = int(os.getenv("TOKEN_HOURS", "12"))

STATIC_DIR = Path(os.getenv("STATIC_DIR", BASE_DIR.parent / "static"))
SAMPLES_DIR = BASE_DIR / "samples"

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "30"))
