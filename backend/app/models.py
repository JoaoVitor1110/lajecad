from datetime import datetime, timezone

from sqlalchemy import (JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, LargeBinary, String,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def agora() -> datetime:
    return datetime.now(timezone.utc)


class Empresa(Base):
    """Uma fábrica cliente. Todos os dados de negócio pertencem a uma empresa."""

    __tablename__ = "empresas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nome: Mapped[str] = mapped_column(String(160))
    cnpj: Mapped[str] = mapped_column(String(20), default="")
    plano: Mapped[str] = mapped_column(String(20), default="basico")  # basico, profissional, fabrica
    ativa: Mapped[bool] = mapped_column(Boolean, default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    # logo da fábrica, impresso na proposta e no projeto
    logo: Mapped[bytes | None] = mapped_column(LargeBinary)
    logo_tipo: Mapped[str | None] = mapped_column(String(40))
    logo_hash: Mapped[str | None] = mapped_column(String(64))


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # vazio só para o super administrador, que não pertence a nenhuma fábrica
    empresa_id: Mapped[int | None] = mapped_column(ForeignKey("empresas.id", name="fk_usuarios_empresa"), index=True)
    nome: Mapped[str] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    senha_hash: Mapped[str | None] = mapped_column(String(255))  # vazio enquanto o convite não for aceito
    papel: Mapped[str] = mapped_column(String(20), default="vendedor")  # dono, gerente, vendedor, visualizador
    superadmin: Mapped[bool] = mapped_column(Boolean, default=False)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)
    # incrementado ao trocar a senha: invalida as sessões abertas
    token_versao: Mapped[int] = mapped_column(Integer, default=0)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    ultimo_acesso: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class TokenSenha(Base):
    """Link de uso único para aceitar convite ou redefinir senha. Só o hash do token fica no banco."""

    __tablename__ = "tokens_senha"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", name="fk_tokens_usuario", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    tipo: Mapped[str] = mapped_column(String(20))  # convite, redefinicao
    expira_em: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    usado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class SistemaLaje(Base):
    """Um tipo de laje que a fábrica vende (ex.: Treliçada H12 com EPS)."""

    __tablename__ = "sistemas_laje"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id", name="fk_sistemas_empresa"), index=True)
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
    """Dados da fábrica e parâmetros gerais de cálculo, um registro por empresa."""

    __tablename__ = "configuracao"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(
        ForeignKey("empresas.id", name="fk_configuracao_empresa"), unique=True)
    dados: Mapped[dict] = mapped_column(JSON, default=dict)


class Orcamento(Base):
    __tablename__ = "orcamentos"
    __table_args__ = (
        UniqueConstraint("empresa_id", "numero", name="uq_orcamentos_empresa_numero"),
        Index("ix_orcamentos_empresa_status", "empresa_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id", name="fk_orcamentos_empresa"), index=True)
    numero: Mapped[int] = mapped_column(Integer)  # sequência própria de cada fábrica
    criado_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", name="fk_orcamentos_usuario", ondelete="SET NULL"))
    cliente: Mapped[str] = mapped_column(String(160))
    obra: Mapped[str] = mapped_column(String(200), default="")
    cidade: Mapped[str] = mapped_column(String(120), default="")
    telefone: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(20), default="rascunho")
    area_m2: Mapped[float] = mapped_column(Float, default=0)
    total: Mapped[float] = mapped_column(Float, default=0)
    dados: Mapped[dict] = mapped_column(JSON, default=dict)  # paineis, paginação, itens e preços
    resumo: Mapped[dict] = mapped_column(JSON, default=dict)  # sistemas, m², vigotas e avisos (para o painel)
    status_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)  # última mudança de status
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora, onupdate=agora)


class Projeto(Base):
    """Projeto da laje emitido para produção: é a ordem de fabricação (OF).

    Sai de um orçamento aprovado e pode cobrir só parte dele (ex.: térreo agora, superior depois).
    """

    __tablename__ = "projetos"
    __table_args__ = (
        UniqueConstraint("empresa_id", "numero", name="uq_projetos_empresa_numero"),
        Index("ix_projetos_empresa_status", "empresa_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id", name="fk_projetos_empresa"), index=True)
    numero: Mapped[int] = mapped_column(Integer)  # sequência própria de cada fábrica (P-0001)
    orcamento_id: Mapped[int] = mapped_column(
        ForeignKey("orcamentos.id", name="fk_projetos_orcamento", ondelete="CASCADE"), index=True)
    criado_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", name="fk_projetos_usuario", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(20), default="emitido")  # emitido, em_producao, produzido, cancelado
    area_m2: Mapped[float] = mapped_column(Float, default=0)
    paineis: Mapped[list] = mapped_column(JSON, default=list)  # ids dos ambientes do orçamento que entram aqui
    dados: Mapped[dict] = mapped_column(JSON, default=dict)  # ambientes paginados, produção e dados da fábrica
    observacoes: Mapped[str] = mapped_column(String(2000), default="")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    status_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
