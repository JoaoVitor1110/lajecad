from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def agora() -> datetime:
    return datetime.now(timezone.utc)


class SistemaLaje(Base):
    """Um tipo de laje que a fábrica vende (ex.: Treliçada H12 com EPS)."""

    __tablename__ = "sistemas_laje"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    altura_cm: Mapped[float] = mapped_column(Float)  # altura total da laje (enchimento + capa)
    enchimento: Mapped[str] = mapped_column(String(40))  # EPS, Cerâmica...
    intereixo_m: Mapped[float] = mapped_column(Float)  # distância entre eixos de vigotas
    comp_bloco_m: Mapped[float] = mapped_column(Float)  # comprimento de cada bloco ao longo da vigota
    consumo_concreto_m3m2: Mapped[float] = mapped_column(Float)
    vao_max_m: Mapped[float] = mapped_column(Float)  # vão máximo pela tabela da fábrica
    preco_vigota_m: Mapped[float] = mapped_column(Float)
    preco_bloco_un: Mapped[float] = mapped_column(Float)
    ativo: Mapped[int] = mapped_column(Integer, default=1)


class Configuracao(Base):
    """Linha única com dados da fábrica e parâmetros gerais de cálculo."""

    __tablename__ = "configuracao"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dados: Mapped[dict] = mapped_column(JSON, default=dict)


class Orcamento(Base):
    __tablename__ = "orcamentos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cliente: Mapped[str] = mapped_column(String(160))
    obra: Mapped[str] = mapped_column(String(200), default="")
    cidade: Mapped[str] = mapped_column(String(120), default="")
    telefone: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(20), default="rascunho")
    area_m2: Mapped[float] = mapped_column(Float, default=0)
    total: Mapped[float] = mapped_column(Float, default=0)
    dados: Mapped[dict] = mapped_column(JSON, default=dict)  # paineis, paginação, itens e preços
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)
