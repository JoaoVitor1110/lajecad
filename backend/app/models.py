import re
import unicodedata
from datetime import date, datetime, timezone

from sqlalchemy import (JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, LargeBinary, Numeric, String,
                        UniqueConstraint, event)
from sqlalchemy.orm import Mapped, deferred, mapped_column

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
    # assinatura: teste, ativa, atrasada, cancelada ou isenta (cliente fundador, cortesia, fábricas de antes da cobrança)
    assinatura: Mapped[str] = mapped_column(String(20), default="teste")
    teste_ate: Mapped[date | None] = mapped_column(Date)
    atraso_desde: Mapped[date | None] = mapped_column(Date)  # vencimento da cobrança em atraso
    acesso_ate: Mapped[date | None] = mapped_column(Date)  # cancelada: usa até o fim do período já pago
    asaas_cliente: Mapped[str | None] = mapped_column(String(40))
    asaas_assinatura: Mapped[str | None] = mapped_column(String(40), index=True)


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
    # dinheiro em decimal exato; asdecimal=False para a API continuar devolvendo número comum
    preco_vigota_m: Mapped[float] = mapped_column(Numeric(12, 4, asdecimal=False))
    preco_bloco_un: Mapped[float] = mapped_column(Numeric(12, 4, asdecimal=False))
    peso_vigota_kg_m: Mapped[float] = mapped_column(Float, default=10.0)  # para o peso da carga
    peso_bloco_kg: Mapped[float] = mapped_column(Float, default=0.3)
    ativo: Mapped[int] = mapped_column(Integer, default=1)


class Configuracao(Base):
    """Dados da fábrica e parâmetros gerais de cálculo, um registro por empresa."""

    __tablename__ = "configuracao"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(
        ForeignKey("empresas.id", name="fk_configuracao_empresa"), unique=True)
    dados: Mapped[dict] = mapped_column(JSON, default=dict)


class Cliente(Base):
    """Cliente da fábrica. O orçamento guarda a própria cópia do nome e do telefone (a proposta não muda se o cadastro
    mudar depois) e aponta para cá para juntar o histórico."""

    __tablename__ = "clientes"
    __table_args__ = (Index("ix_clientes_empresa_nome", "empresa_id", "nome"),
                      Index("ix_clientes_empresa_nome_busca", "empresa_id", "nome_busca"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id", name="fk_clientes_empresa"))
    nome: Mapped[str] = mapped_column(String(160))
    telefone: Mapped[str] = mapped_column(String(40), default="")
    email: Mapped[str] = mapped_column(String(160), default="")
    cidade: Mapped[str] = mapped_column(String(120), default="")
    observacoes: Mapped[str] = mapped_column(String(2000), default="")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    # para buscar no banco sem diferença de maiúsculas e acentos (preenchidas sozinhas a cada gravação)
    nome_busca: Mapped[str] = mapped_column(String(160), default="")
    cidade_busca: Mapped[str] = mapped_column(String(120), default="")
    telefone_digitos: Mapped[str] = mapped_column(String(40), default="")


def texto_busca(texto: str) -> str:
    """"  José  da SILVA " → "jose da silva": sem acentos, sem maiúsculas e com espaços simples."""
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return " ".join(sem_acento.split()).casefold()


def so_digitos(texto: str) -> str:
    return re.sub(r"\D", "", texto or "")


@event.listens_for(Cliente, "before_insert")
@event.listens_for(Cliente, "before_update")
def _campos_de_busca(_mapper, _conexao, c: Cliente) -> None:
    c.nome_busca, c.cidade_busca, c.telefone_digitos = texto_busca(c.nome), texto_busca(c.cidade), so_digitos(c.telefone)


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
    cliente_id: Mapped[int | None] = mapped_column(
        ForeignKey("clientes.id", name="fk_orcamentos_cliente", ondelete="SET NULL"), index=True)
    cliente: Mapped[str] = mapped_column(String(160))
    obra: Mapped[str] = mapped_column(String(200), default="")
    cidade: Mapped[str] = mapped_column(String(120), default="")
    telefone: Mapped[str] = mapped_column(String(40), default="")
    status: Mapped[str] = mapped_column(String(20), default="rascunho")
    area_m2: Mapped[float] = mapped_column(Float, default=0)
    total: Mapped[float] = mapped_column(Numeric(14, 2, asdecimal=False), default=0)
    dados: Mapped[dict] = mapped_column(JSON, default=dict)  # paineis, paginação, itens e preços
    # a planta importada (linhas e textos do desenho) pesa centenas de KB: coluna própria, só carregada quando usada
    planta: Mapped[dict | None] = deferred(mapped_column(JSON, nullable=True))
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
    # emitido, em_producao, produzido, entregue (pela logística), cancelado
    status: Mapped[str] = mapped_column(String(20), default="emitido")
    area_m2: Mapped[float] = mapped_column(Float, default=0)
    paineis: Mapped[list] = mapped_column(JSON, default=list)  # ids dos ambientes do orçamento que entram aqui
    dados: Mapped[dict] = mapped_column(JSON, default=dict)  # ambientes paginados, produção e dados da fábrica
    # projetos novos leem a planta do orçamento (não há edição com projeto ativo); só os antigos podem ter cópia aqui
    planta: Mapped[dict | None] = deferred(mapped_column(JSON, nullable=True))
    observacoes: Mapped[str] = mapped_column(String(2000), default="")
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    status_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)


class Veiculo(Base):
    __tablename__ = "veiculos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id", name="fk_veiculos_empresa"), index=True)
    nome: Mapped[str] = mapped_column(String(120))  # ex.: VW 24.250 (Munck)
    placa: Mapped[str] = mapped_column(String(10), default="")
    tipo: Mapped[str] = mapped_column(String(40), default="")  # Munck, Truck, VUC...
    capacidade_kg: Mapped[float] = mapped_column(Float, default=0)
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class MembroEquipe(Base):
    """Motorista ou ajudante de entrega. Não precisa ter login no sistema."""

    __tablename__ = "equipe_entrega"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id", name="fk_equipe_empresa"), index=True)
    nome: Mapped[str] = mapped_column(String(120))
    funcao: Mapped[str] = mapped_column(String(20), default="motorista")  # motorista, ajudante
    telefone: Mapped[str] = mapped_column(String(40), default="")
    ativo: Mapped[bool] = mapped_column(Boolean, default=True)


class Entrega(Base):
    """Uma viagem até a obra levando um ou mais projetos (OF). Impressa como romaneio."""

    __tablename__ = "entregas"
    __table_args__ = (
        UniqueConstraint("empresa_id", "numero", name="uq_entregas_empresa_numero"),
        Index("ix_entregas_empresa_data", "empresa_id", "data"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id", name="fk_entregas_empresa"), index=True)
    numero: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="programada")  # programada, em_rota, entregue, cancelada
    data: Mapped[date] = mapped_column(Date)
    periodo: Mapped[str] = mapped_column(String(20), default="manha")  # manha, tarde, noite, sabado
    veiculo_id: Mapped[int | None] = mapped_column(ForeignKey("veiculos.id", name="fk_entregas_veiculo"))
    motorista_id: Mapped[int | None] = mapped_column(ForeignKey("equipe_entrega.id", name="fk_entregas_motorista"))
    ajudantes: Mapped[list] = mapped_column(JSON, default=list)  # ids de MembroEquipe
    endereco: Mapped[dict] = mapped_column(JSON, default=dict)  # cep, logradouro, numero, bairro, cidade, complemento
    contato_nome: Mapped[str] = mapped_column(String(160), default="")
    contato_telefone: Mapped[str] = mapped_column(String(40), default="")
    levar: Mapped[dict] = mapped_column(JSON, default=dict)  # blocos, tela, escoras: vão junto?
    itens: Mapped[list] = mapped_column(JSON, default=list)  # o que sobe no caminhão, com peso
    peso_kg: Mapped[float] = mapped_column(Float, default=0)
    area_m2: Mapped[float] = mapped_column(Float, default=0)
    observacoes: Mapped[str] = mapped_column(String(2000), default="")
    recebido_por: Mapped[str] = mapped_column(String(160), default="")
    criado_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", name="fk_entregas_usuario", ondelete="SET NULL"))
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    status_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
    entregue_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EntregaProjeto(Base):
    __tablename__ = "entregas_projetos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entrega_id: Mapped[int] = mapped_column(
        ForeignKey("entregas.id", name="fk_entregas_projetos_entrega", ondelete="CASCADE"), index=True)
    projeto_id: Mapped[int] = mapped_column(ForeignKey("projetos.id", name="fk_entregas_projetos_projeto"), index=True)


class Evento(Base):
    """Histórico: quem fez o quê e quando. Gravado na mesma transação da mudança (sem mudança sem registro)."""

    __tablename__ = "eventos"
    __table_args__ = (
        Index("ix_eventos_empresa_entidade", "empresa_id", "entidade", "entidade_id"),
        Index("ix_eventos_empresa_criado", "empresa_id", "criado_em"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id", name="fk_eventos_empresa"))
    usuario_id: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id", name="fk_eventos_usuario", ondelete="SET NULL"))
    usuario_nome: Mapped[str] = mapped_column(String(160), default="")  # fica mesmo se o usuário sair
    # orcamento, projeto, entrega, cliente, usuario, sistema, configuracao
    entidade: Mapped[str] = mapped_column(String(20))
    entidade_id: Mapped[int | None] = mapped_column(Integer)
    acao: Mapped[str] = mapped_column(String(40))
    resumo: Mapped[str] = mapped_column(String(300))  # frase pronta para mostrar
    detalhes: Mapped[dict] = mapped_column(JSON, default=dict)
    criado_em: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=agora)
