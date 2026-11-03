from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy.orm import Session

from ..auth import Sessao, exigir, sessao_empresa
from ..dinheiro import arredondar
from ..historico import diferencas, moeda, registrar
from ..db import get_db
from ..models import Configuracao, Empresa, SistemaLaje
from ..seed import CONFIG_PADRAO
from .empresa import logo_url

router = APIRouter(prefix="/api", tags=["cadastros"])


class ItemAdicional(BaseModel):
    """Item do catálogo de adicionais (lajota, ferragem, viga, montagem...) que o vendedor marca no orçamento."""

    id: str = Field(min_length=1, max_length=40)
    nome: str = Field(min_length=1, max_length=120)
    unidade: str = Field(default="un", max_length=10)
    preco: float = Field(ge=0)
    pergunta: str = Field(default="", max_length=160)
    calculo: Literal["manual", "por_m2"] = "manual"
    fator: float = Field(default=1.0, ge=0)
    ativo: bool = True

    @field_validator("preco")
    @classmethod
    def _preco(cls, v: float) -> float:
        return arredondar(v, 4)


class Calculo(BaseModel):
    """Parâmetros de cálculo: divisores precisam ser positivos (zero derrubava todo orçamento da fábrica)."""

    model_config = {"extra": "allow"}
    apoio_m: float = Field(ge=0, le=1)
    arredondamento_m: float = Field(ge=0.001, le=5)
    vao_nervura_m: float = Field(gt=0)
    esp_linhas_escora_m: float = Field(ge=0.1)
    esp_escoras_m: float = Field(ge=0.1)
    area_painel_tela_m2: float = Field(ge=0.1)
    transpasse_tela: float = Field(ge=0, le=5)
    peso_tela_painel_kg: float = Field(ge=0)
    peso_escora_kg: float = Field(ge=0)


class SistemaEntrada(BaseModel):
    # medidas zeradas travavam o cálculo (intereixo 0 = laço infinito, bloco 0 = divisão por zero)
    nome: str = Field(min_length=1, max_length=120)
    altura_cm: float = Field(gt=0, le=200)
    enchimento: str = Field(max_length=60)
    intereixo_m: float = Field(ge=0.1, le=5)
    comp_bloco_m: float = Field(ge=0.05, le=10)
    consumo_concreto_m3m2: float = Field(ge=0, le=1)
    vao_max_m: float = Field(gt=0, le=50)
    preco_vigota_m: float = Field(ge=0)
    preco_bloco_un: float = Field(ge=0)
    peso_vigota_kg_m: float = Field(default=10.5, ge=0)
    peso_bloco_kg: float = Field(default=0.35, ge=0)
    ativo: int = 1

    @field_validator("preco_vigota_m", "preco_bloco_un")
    @classmethod
    def _preco(cls, v: float) -> float:
        return arredondar(v, 4)


def _dict(s: SistemaLaje) -> dict:
    return {c.name: getattr(s, c.name) for c in SistemaLaje.__table__.columns if c.name != "empresa_id"}


def _sistema(db: Session, sessao: Sessao, sistema_id: int) -> SistemaLaje:
    s = db.get(SistemaLaje, sistema_id)
    if s is None or s.empresa_id != sessao.empresa_id:
        raise HTTPException(404, "Sistema não encontrado.")
    return s


def _configuracao(db: Session, sessao: Sessao) -> Configuracao:
    return db.query(Configuracao).filter(Configuracao.empresa_id == sessao.empresa_id).one()


@router.get("/sistemas")
def listar_sistemas(sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    consulta = (db.query(SistemaLaje).filter(SistemaLaje.empresa_id == sessao.empresa_id)
                .order_by(SistemaLaje.altura_cm, SistemaLaje.nome))
    return [_dict(s) for s in consulta]


@router.post("/sistemas")
def criar_sistema(dados: SistemaEntrada, sessao: Sessao = Depends(exigir("precos.editar")),
                  db: Session = Depends(get_db)):
    s = SistemaLaje(empresa_id=sessao.empresa_id, **dados.model_dump())
    db.add(s)
    db.flush()
    registrar(db, sessao, "sistema", s.id, "criou", f"Cadastrou o sistema {s.nome}")
    db.commit()
    return _dict(s)


@router.put("/sistemas/{sistema_id}")
def atualizar_sistema(sistema_id: int, dados: SistemaEntrada, sessao: Sessao = Depends(exigir("precos.editar")),
                      db: Session = Depends(get_db)):
    s = _sistema(db, sessao, sistema_id)
    antes = _dict(s)
    for k, v in dados.model_dump().items():
        setattr(s, k, v)
    mudou = diferencas(antes, _dict(s), {k: k for k in dados.model_dump()})
    if mudou:
        precos = {k: v for k, v in mudou.items() if k.startswith("preco")}
        texto = (f"Alterou os preços do sistema {s.nome}: " + ", ".join(
                     f"{'vigota' if 'vigota' in k else 'bloco'} {moeda(v['de'] or 0)} → {moeda(v['para'] or 0)}"
                     for k, v in precos.items())
                 if precos else f"Alterou o sistema {s.nome}: {', '.join(mudou)}")
        registrar(db, sessao, "sistema", s.id, "editou", texto, mudou)
    db.commit()
    return _dict(s)


@router.delete("/sistemas/{sistema_id}")
def excluir_sistema(sistema_id: int, sessao: Sessao = Depends(exigir("precos.editar")),
                    db: Session = Depends(get_db)):
    s = _sistema(db, sessao, sistema_id)
    s.ativo = 0  # mantém o histórico dos orçamentos antigos
    registrar(db, sessao, "sistema", s.id, "removeu", f"Removeu o sistema {s.nome}")
    db.commit()
    return {"ok": True}


@router.get("/configuracao")
def ler_configuracao(sessao: Sessao = Depends(sessao_empresa), db: Session = Depends(get_db)):
    return _com_logo(db, sessao, _configuracao(db, sessao).dados)


def _com_logo(db: Session, sessao: Sessao, dados: dict) -> dict:
    # campos novos (de versões mais recentes) aparecem com o valor padrão em configurações antigas
    completos = {secao: ({**padrao, **dados.get(secao, {})} if isinstance(padrao, dict) else dados.get(secao, padrao))
                 for secao, padrao in CONFIG_PADRAO.items()}
    # o logo fica na empresa; a configuração devolve só o endereço dele
    return {**dados, **completos, "logo_url": logo_url(db.get(Empresa, sessao.empresa_id))}


@router.put("/configuracao")
def salvar_configuracao(dados: dict, sessao: Sessao = Depends(exigir("config.editar")),
                        db: Session = Depends(get_db)):
    cfg = _configuracao(db, sessao)
    novos = {k: v for k, v in dados.items() if k != "logo_url"}
    if "adicionais" in novos:
        try:
            novos["adicionais"] = [ItemAdicional(**i).model_dump() for i in novos["adicionais"]]
        except (TypeError, ValidationError) as exc:
            raise HTTPException(422, f"Itens adicionais inválidos: {exc}") from exc
    if "calculo" in novos:
        try:
            novos["calculo"] = Calculo(**{**CONFIG_PADRAO["calculo"], **novos["calculo"]}).model_dump()
        except (TypeError, ValidationError) as exc:
            raise HTTPException(422, f"Parâmetros de cálculo inválidos: {exc}") from exc
    secoes = {"fabrica": "dados da fábrica", "precos": "preços", "calculo": "parâmetros de cálculo", "comercial": "condições",
              "adicionais": "itens adicionais"}
    mudou = [rotulo for secao, rotulo in secoes.items() if (cfg.dados or {}).get(secao) != novos.get(secao)]
    if mudou:
        registrar(db, sessao, "configuracao", None, "editou", f"Alterou as configurações: {', '.join(mudou)}",
                  diferencas(cfg.dados or {}, novos, {s: s for s in secoes}))
    cfg.dados = novos
    db.commit()
    return _com_logo(db, sessao, cfg.dados)
