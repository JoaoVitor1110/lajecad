"""Cópia de segurança do banco inteiro (todas as fábricas) num .zip, e a restauração dela.

O arquivo tem um manifesto (versão do banco, data, contagem de linhas) e uma tabela por arquivo, uma linha JSON por
registro. Funciona igual no PostgreSQL e no SQLite, sem depender do pg_dump.

Uso pela linha de comando (com DATABASE_URL apontando para o banco):

    python -m app.backup exportar [arquivo.zip]
    python -m app.backup restaurar arquivo.zip [--apagar-dados-atuais]
"""

from __future__ import annotations

import base64
from contextlib import contextmanager
import json
import logging
import re
import sys
import threading
import time
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path

from sqlalchemy import Date, DateTime, Engine, LargeBinary, Table, func, inspect, select, text

from . import models  # noqa: F401  (registra as tabelas)
from .config import APP_NAME, BACKUP_DIAS, BACKUP_DIR
from .db import Base, engine
from .migracoes import migrar, versao_atual

log = logging.getLogger(__name__)

FORMATO = 1
NOME_ARQUIVO = re.compile(r"^lajecad-\d{8}-\d{6}\.zip$")
LOTE = 500


class ErroBackup(ValueError):
    pass


def _tabelas() -> list[Table]:
    return list(Base.metadata.sorted_tables)  # pais antes dos filhos (chaves estrangeiras)


def _para_json(valor):
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    if isinstance(valor, (bytes, memoryview)):
        return {"$b64": base64.b64encode(bytes(valor)).decode()}
    return valor


def _do_json(tabela: Table, linha: dict) -> dict:
    saida = {}
    for nome, valor in linha.items():
        tipo = tabela.c[nome].type
        if valor is not None and isinstance(tipo, DateTime):
            valor = datetime.fromisoformat(valor)
        elif valor is not None and isinstance(tipo, Date):
            valor = date.fromisoformat(valor)
        elif isinstance(valor, dict) and isinstance(tipo, LargeBinary) and "$b64" in valor:
            valor = base64.b64decode(valor["$b64"])
        saida[nome] = valor
    return saida


@contextmanager
def _foto(motor: Engine):
    """Conexão que lê o banco inteiro como estava num instante só, mesmo com gente trabalhando durante a cópia.
    No PostgreSQL, o padrão (READ COMMITTED) deixaria cada tabela num momento diferente."""
    with motor.connect() as conn:
        if motor.dialect.name == "postgresql":
            conn = conn.execution_options(isolation_level="REPEATABLE READ", postgresql_readonly=True)
        with conn.begin():
            yield conn


def exportar(destino: Path | str, motor: Engine = engine) -> dict:
    """Grava a cópia em `destino` e devolve o manifesto."""
    destino = Path(destino)
    contagem = {}
    temporario = destino.with_suffix(".parcial")
    with _foto(motor) as conn, zipfile.ZipFile(temporario, "w", zipfile.ZIP_DEFLATED) as zf:
        for tabela in _tabelas():
            n = 0
            with zf.open(f"tabelas/{tabela.name}.jsonl", "w") as arq:
                for linha in conn.execute(select(tabela)).mappings().yield_per(LOTE):
                    arq.write((json.dumps({k: _para_json(v) for k, v in linha.items()}, ensure_ascii=False) + "\n").encode())
                    n += 1
            contagem[tabela.name] = n
        manifesto = {
            "app": APP_NAME, "formato": FORMATO, "versao_banco": versao_atual(motor),
            "criado_em": datetime.now(timezone.utc).isoformat(), "linhas": contagem,
        }
        zf.writestr("manifesto.json", json.dumps(manifesto, ensure_ascii=False, indent=2))
    temporario.replace(destino)  # só aparece com o nome final quando está completo
    return manifesto


def ler_manifesto(origem: Path | str) -> dict:
    try:
        with zipfile.ZipFile(origem) as zf:
            manifesto = json.loads(zf.read("manifesto.json"))
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError) as exc:
        raise ErroBackup("Arquivo de backup inválido ou incompleto.") from exc
    if manifesto.get("formato") != FORMATO:
        raise ErroBackup(f"Formato de backup {manifesto.get('formato')} não suportado.")
    return manifesto


def _linhas_existentes(conn) -> int:
    return sum(conn.execute(select(func.count()).select_from(t)).scalar() for t in _tabelas())


def restaurar(origem: Path | str, motor: Engine = engine, apagar_dados_atuais: bool = False) -> dict:
    """Restaura a cópia num banco vazio (ou apagando o que houver, se pedido) e leva o banco à versão atual."""
    manifesto = ler_manifesto(origem)
    # recria a estrutura na versão em que a cópia foi feita, carrega os dados e só então atualiza
    migrar(motor, ate=manifesto["versao_banco"] or "head")
    with zipfile.ZipFile(origem) as zf, motor.begin() as conn:
        if _linhas_existentes(conn):
            if not apagar_dados_atuais:
                raise ErroBackup("O banco de destino já tem dados. Use um banco vazio ou --apagar-dados-atuais.")
            for tabela in reversed(_tabelas()):
                conn.execute(tabela.delete())
        existentes = set(inspect(conn).get_table_names())
        for tabela in _tabelas():
            nome = f"tabelas/{tabela.name}.jsonl"
            if tabela.name not in existentes or nome not in zf.namelist():
                continue  # tabela criada por migração posterior à cópia
            colunas = {c["name"] for c in inspect(conn).get_columns(tabela.name)}
            lote = []
            with zf.open(nome) as arq:
                for bruta in arq:
                    linha = {k: v for k, v in json.loads(bruta).items() if k in colunas}
                    lote.append(_do_json(tabela, linha))
                    if len(lote) >= LOTE:
                        conn.execute(tabela.insert(), lote)
                        lote = []
            if lote:
                conn.execute(tabela.insert(), lote)
        if motor.dialect.name == "postgresql":
            # os contadores de id continuam depois do maior id restaurado
            for tabela in _tabelas():
                if "id" in tabela.c and tabela.c.id.primary_key:
                    conn.execute(text(
                        f"SELECT setval(pg_get_serial_sequence('{tabela.name}', 'id'), "
                        f"COALESCE(MAX(id), 1), MAX(id) IS NOT NULL) FROM {tabela.name}"))
    migrar(motor)
    return manifesto


# --- cópias automáticas ---------------------------------------------------------------------------------------

def listar(pasta: Path = BACKUP_DIR) -> list[dict]:
    if not pasta.is_dir():
        return []
    arquivos = sorted((p for p in pasta.iterdir() if NOME_ARQUIVO.match(p.name)), reverse=True)
    return [{"nome": p.name, "tamanho": p.stat().st_size,
             "criado_em": datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat()} for p in arquivos]


def fazer_backup(pasta: Path = BACKUP_DIR, motor: Engine = engine, guardar: int = BACKUP_DIAS) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"lajecad-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.zip"
    exportar(destino, motor)
    for antigo in [pasta / a["nome"] for a in listar(pasta)][guardar:]:
        antigo.unlink(missing_ok=True)
    return destino


def backup_se_precisar(pasta: Path = BACKUP_DIR, motor: Engine = engine, intervalo_h: float = 23) -> Path | None:
    """Faz a cópia se a mais recente tiver mais de `intervalo_h` horas (ou se não houver nenhuma)."""
    recentes = listar(pasta)
    if recentes:
        idade = time.time() - (pasta / recentes[0]["nome"]).stat().st_mtime
        if idade < intervalo_h * 3600:
            return None
    return fazer_backup(pasta, motor)


def iniciar_agendador(pasta: Path = BACKUP_DIR) -> threading.Thread:
    """Confere de hora em hora, numa thread à parte, se já passou um dia desde a última cópia."""

    def laco():
        while True:
            try:
                feito = backup_se_precisar(pasta)
                if feito:
                    log.info("Backup automático gravado em %s", feito)
            except Exception:  # um backup que falha não pode derrubar o app; fica no log
                log.exception("Falha no backup automático")
            time.sleep(3600)

    t = threading.Thread(target=laco, name="backup-automatico", daemon=True)
    t.start()
    return t


def _main(args: list[str]) -> int:
    if not args or args[0] not in ("exportar", "restaurar"):
        print(__doc__)
        return 2
    if args[0] == "exportar":
        destino = Path(args[1]) if len(args) > 1 else Path(f"lajecad-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.zip")
        m = exportar(destino)
        print(f"Backup gravado em {destino} ({sum(m['linhas'].values())} registros, banco {m['versao_banco']}).")
        return 0
    if len(args) < 2:
        print("Informe o arquivo: python -m app.backup restaurar arquivo.zip")
        return 2
    try:
        m = restaurar(args[1], apagar_dados_atuais="--apagar-dados-atuais" in args)
    except ErroBackup as exc:
        print(f"Erro: {exc}")
        return 1
    print(f"Restaurado o backup de {m['criado_em']} ({sum(m['linhas'].values())} registros).")
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
