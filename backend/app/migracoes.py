"""Aplica as migrações do banco ao iniciar a aplicação."""

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from .config import BASE_DIR, DATABASE_URL
from .db import engine


def _config() -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(BASE_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", DATABASE_URL.replace("%", "%%"))
    return cfg


def migrar() -> None:
    cfg = _config()
    tabelas = inspect(engine).get_table_names()
    # banco criado pelo MVP (antes das migrações): já tem as tabelas da versão 0001
    if "alembic_version" not in tabelas and "orcamentos" in tabelas:
        command.stamp(cfg, "0001")
    command.upgrade(cfg, "head")
