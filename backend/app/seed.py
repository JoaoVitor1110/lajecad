"""Dados iniciais. Os preços são valores de exemplo: cada fábrica ajusta os seus na tela de Sistemas & Preços."""

from sqlalchemy.orm import Session

from .models import Configuracao, SistemaLaje

SISTEMAS_EXEMPLO = [
    dict(nome="Treliçada H8 · EPS", altura_cm=12, enchimento="EPS", intereixo_m=0.42, comp_bloco_m=1.00,
         consumo_concreto_m3m2=0.055, vao_max_m=4.0, preco_vigota_m=9.50, preco_bloco_un=6.00),
    dict(nome="Treliçada H12 · EPS", altura_cm=16, enchimento="EPS", intereixo_m=0.42, comp_bloco_m=1.00,
         consumo_concreto_m3m2=0.065, vao_max_m=5.0, preco_vigota_m=11.50, preco_bloco_un=8.00),
    dict(nome="Treliçada H16 · EPS", altura_cm=20, enchimento="EPS", intereixo_m=0.42, comp_bloco_m=1.00,
         consumo_concreto_m3m2=0.075, vao_max_m=6.0, preco_vigota_m=13.50, preco_bloco_un=10.00),
    dict(nome="Treliçada H8 · Cerâmica", altura_cm=12, enchimento="Cerâmica", intereixo_m=0.42, comp_bloco_m=0.20,
         consumo_concreto_m3m2=0.050, vao_max_m=3.8, preco_vigota_m=9.50, preco_bloco_un=1.20),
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
}


def seed(db: Session) -> None:
    if db.query(SistemaLaje).count() == 0:
        db.add_all(SistemaLaje(**s) for s in SISTEMAS_EXEMPLO)
    if db.get(Configuracao, 1) is None:
        db.add(Configuracao(id=1, dados=CONFIG_PADRAO))
    db.commit()
