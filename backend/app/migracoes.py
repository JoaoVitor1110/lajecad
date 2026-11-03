"""Aplica as migrações do banco ao iniciar a aplicação."""

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect, text

from .config import BASE_DIR, DATABASE_URL
from .db import engine


def _config(url: str = DATABASE_URL) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(BASE_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return cfg


def migrar(motor: Engine = engine, ate: str = "head") -> None:
    cfg = _config(motor.url.render_as_string(hide_password=False))
    tabelas = inspect(motor).get_table_names()
    # banco criado pelo MVP (antes das migrações): já tem as tabelas da versão 0001
    if "alembic_version" not in tabelas and "orcamentos" in tabelas:
        command.stamp(cfg, "0001")
    command.upgrade(cfg, ate)


def versao_atual(motor: Engine = engine) -> str | None:
    """Revisão do Alembic em que o banco está (None se ainda não migrado)."""
    if "alembic_version" not in inspect(motor).get_table_names():
        return None
    with motor.connect() as conn:
        return conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
