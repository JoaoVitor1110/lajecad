"""Dados iniciais. Os preços são valores de exemplo: cada fábrica ajusta os seus na tela de Sistemas & Preços."""

import copy
import logging

from sqlalchemy.orm import Session

from .auth import gerar_hash
from .config import (ADMIN_EMAIL, ADMIN_NOME, ADMIN_PASSWORD, RESET_ADMIN_PASSWORD, SECRET_KEY,
                     SECRET_KEY_PADRAO)
from .assinatura import iniciar_teste
from .models import Configuracao, Empresa, SistemaLaje, Usuario

log = logging.getLogger("lajecad")

SISTEMAS_EXEMPLO = [
    dict(nome="Treliçada H8 · EPS", altura_cm=12, enchimento="EPS", intereixo_m=0.42, comp_bloco_m=1.00,
         consumo_concreto_m3m2=0.055, vao_max_m=4.0, preco_vigota_m=9.50, preco_bloco_un=6.00,
         peso_vigota_kg_m=9.5, peso_bloco_kg=0.25),
    dict(nome="Treliçada H12 · EPS", altura_cm=16, enchimento="EPS", intereixo_m=0.42, comp_bloco_m=1.00,
         consumo_concreto_m3m2=0.065, vao_max_m=5.0, preco_vigota_m=11.50, preco_bloco_un=8.00,
         peso_vigota_kg_m=10.5, peso_bloco_kg=0.35),
    dict(nome="Treliçada H16 · EPS", altura_cm=20, enchimento="EPS", intereixo_m=0.42, comp_bloco_m=1.00,
         consumo_concreto_m3m2=0.075, vao_max_m=6.0, preco_vigota_m=13.50, preco_bloco_un=10.00,
         peso_vigota_kg_m=11.5, peso_bloco_kg=0.45),
    dict(nome="Treliçada H8 · Cerâmica", altura_cm=12, enchimento="Cerâmica", intereixo_m=0.42, comp_bloco_m=0.20,
         consumo_concreto_m3m2=0.050, vao_max_m=3.8, preco_vigota_m=9.50, preco_bloco_un=1.20,
         peso_vigota_kg_m=9.5, peso_bloco_kg=1.9),
]

CONFIG_PADRAO = {
    "fabrica": {
        "nome": "Fábrica de Lajes Exemplo",
        "cnpj": "00.000.000/0001-00",
        "telefone": "(00) 0000-0000",
        "email": "contato@exemplo.com.br",
        "cidade": "Sua cidade - UF",
    },
    "calculo": {
        "apoio_m": 0.05,  # quanto a vigota entra no apoio em cada lado
        "arredondamento_m": 0.10,  # vigotas produzidas de 10 em 10 cm
        "vao_nervura_m": 4.0,  # acima disso, recomenda nervura de travamento
        "esp_linhas_escora_m": 1.30,
        "esp_escoras_m": 1.00,
        "area_painel_tela_m2": 6.0,  # painel 2,0 × 3,0 m
        "transpasse_tela": 0.10,
        "peso_tela_painel_kg": 6.0,  # painel Q-61 de 2,0 × 3,0 m
        "peso_escora_kg": 12.0,
    },
    "precos": {
        "concreto_m3": 520.00,
        "tela_painel": 85.00,
        "escora_un": 3.50,
        "frete_km": 6.00,
    },
    "comercial": {
        "margem_padrao": 0.0,
        "validade_dias": 15,
        "condicoes": "50% na aprovação e 50% na entrega. Frete incluso até a obra.",
        "observacoes": "Projeto de paginação sujeito à conferência do engenheiro responsável. Não inclui montagem.",
    },
    # itens que o vendedor pode acrescentar ao orçamento; preços de exemplo, cada fábrica ajusta em Configurações.
    # calculo "manual": o vendedor digita a quantidade; "por_m2": quantidade = área das lajes × fator
    "adicionais": [
        {"id": "viga", "nome": "Viga de sustentação (concreto armado)", "unidade": "m", "preco": 95.00,
         "pergunta": "Vai ter viga de sustentação?", "calculo": "manual", "fator": 1.0, "ativo": True},
        {"id": "ferragem", "nome": "Ferragem adicional (armadura negativa)", "unidade": "kg", "preco": 9.50,
         "pergunta": "Vai precisar de ferragem adicional?", "calculo": "manual", "fator": 1.0, "ativo": True},
        {"id": "lajota", "nome": "Lajota cerâmica avulsa", "unidade": "un", "preco": 1.40,
         "pergunta": "Vai levar lajota avulsa?", "calculo": "manual", "fator": 1.0, "ativo": True},
        {"id": "cinta", "nome": "Cinta de amarração", "unidade": "m", "preco": 38.00,
         "pergunta": "Vai ter cinta de amarração?", "calculo": "manual", "fator": 1.0, "ativo": True},
        {"id": "montagem", "nome": "Montagem da laje (mão de obra)", "unidade": "m²", "preco": 18.00,
         "pergunta": "Incluir a montagem da laje?", "calculo": "por_m2", "fator": 1.0, "ativo": True},
    ],
}



def provisionar_empresa(db: Session, nome: str, cnpj: str = "", plano: str = "basico") -> Empresa:
    """Cria a fábrica com os sistemas de laje e a configuração de exemplo. Não faz commit."""
    empresa = Empresa(nome=nome.strip(), cnpj=cnpj.strip(), plano=plano, ativa=True)
    iniciar_teste(empresa)  # fábrica nova começa no teste grátis
    db.add(empresa)
    db.flush()
    db.add_all(SistemaLaje(empresa_id=empresa.id, **s) for s in SISTEMAS_EXEMPLO)
    dados = copy.deepcopy(CONFIG_PADRAO)
    dados["fabrica"]["nome"] = empresa.nome
    if empresa.cnpj:
        dados["fabrica"]["cnpj"] = empresa.cnpj
    db.add(Configuracao(empresa_id=empresa.id, dados=dados))
    return empresa


def garantir_superadmin(db: Session) -> None:
    """Cria o super administrador definido nas variáveis de ambiente, se ainda não existir."""
    email = ADMIN_EMAIL.strip().lower()
    if not email:
        return
    if SECRET_KEY == SECRET_KEY_PADRAO or ADMIN_PASSWORD == "admin":
        # em produção (Postgres) o app nem sobe assim; este aviso aparece no desenvolvimento
        log.warning("SECRET_KEY ou ADMIN_PASSWORD estão com o valor padrão. Defina valores fortes em produção.")
    usuario = db.query(Usuario).filter(Usuario.email == email).one_or_none()
    if usuario is None:
        db.add(Usuario(nome=ADMIN_NOME, email=email, senha_hash=gerar_hash(ADMIN_PASSWORD),
                       papel="dono", superadmin=True, ativo=True))
    elif RESET_ADMIN_PASSWORD:
        usuario.senha_hash = gerar_hash(ADMIN_PASSWORD)
        usuario.superadmin = True
        usuario.ativo = True
        usuario.token_versao += 1
    db.commit()
