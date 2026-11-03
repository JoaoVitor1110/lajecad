import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

APP_NAME = os.getenv("APP_NAME", "LajeCAD")

# Postgres em produção (ex.: postgresql+psycopg://user:senha@host:5432/db).
# Sem a variável, usa SQLite local para desenvolvimento.
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR.parent / 'dev.db'}")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

SECRET_KEY_PADRAO = "troque-esta-chave-em-producao"
SECRET_KEY = os.getenv("SECRET_KEY", SECRET_KEY_PADRAO)
TOKEN_HOURS = int(os.getenv("TOKEN_HOURS", "12"))


def _sim(nome: str, padrao: str = "false") -> bool:
    return os.getenv(nome, padrao).strip().lower() in ("1", "true", "sim", "yes")


# Super administrador (você): criado na primeira inicialização com estes dados.
# Depois disso a senha é trocada pelo próprio sistema; RESET_ADMIN_PASSWORD=true força a senha da variável.
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@lajecad.local")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin")
ADMIN_NOME = os.getenv("ADMIN_NOME", "Administrador")
RESET_ADMIN_PASSWORD = _sim("RESET_ADMIN_PASSWORD")

# Permite que qualquer fábrica crie a própria conta pela tela de cadastro (plano básico)
PERMITIR_CADASTRO = _sim("PERMITIR_CADASTRO")

CONVITE_DIAS = int(os.getenv("CONVITE_DIAS", "7"))
REDEFINICAO_HORAS = int(os.getenv("REDEFINICAO_HORAS", "48"))

STATIC_DIR = Path(os.getenv("STATIC_DIR", BASE_DIR.parent / "static"))
SAMPLES_DIR = BASE_DIR / "samples"

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "30"))

# cópia diária automática do banco (um .zip por dia, guarda os últimos BACKUP_DIAS); em Docker, monte um volume
BACKUP_DIR = Path(os.getenv("BACKUP_DIR", BASE_DIR.parent / "backups"))
BACKUP_DIAS = int(os.getenv("BACKUP_DIAS", "14"))
BACKUP_AUTOMATICO = _sim("BACKUP_AUTOMATICO", "true")

# Rodar no computador com Postgres (docker compose) e as senhas de exemplo. Nunca em produção.
MODO_DESENVOLVIMENTO = _sim("MODO_DESENVOLVIMENTO")


def problemas_de_seguranca(database_url: str = DATABASE_URL, secret_key: str = SECRET_KEY,
                           admin_password: str = ADMIN_PASSWORD) -> list[str]:
    """O que impede subir em produção. Com SQLite (desenvolvimento e testes) nada é exigido."""
    if database_url.startswith("sqlite"):
        return []
    problemas = []
    if secret_key == SECRET_KEY_PADRAO or len(secret_key) < 32:
        problemas.append("SECRET_KEY está com o valor padrão ou curta demais (mínimo 32 caracteres). Com ela, qualquer "
                         "pessoa consegue se passar por qualquer usuário. Gere uma com: "
                         'python -c "import secrets; print(secrets.token_urlsafe(48))"')
    if admin_password == "admin" or len(admin_password) < 8:
        problemas.append("ADMIN_PASSWORD está com o valor padrão ou curta demais (mínimo 8 caracteres).")
    return problemas

# E-mail (convites, nova senha e "esqueci minha senha"). Sem SMTP_HOST, os links continuam sendo copiados à mão.
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USUARIO = os.getenv("SMTP_USUARIO", "")
SMTP_SENHA = os.getenv("SMTP_SENHA", "")
SMTP_REMETENTE = os.getenv("SMTP_REMETENTE", "")  # ex.: LajeCAD <nao-responda@seudominio.com.br>
SMTP_TLS = _sim("SMTP_TLS", "true")  # STARTTLS na porta 587; na 465 usa SSL direto
# endereço público do sistema, para os links dos e-mails (sem ele, usa o endereço pelo qual o pedido chegou)
APP_URL = os.getenv("APP_URL", "").rstrip("/")

# Assinatura (cobrança recorrente pelo Asaas). Sem ASAAS_API_KEY, a tela de assinatura avisa que a cobrança
# automática não está configurada e nada é bloqueado por falta de pagamento além do fim do teste.
ASAAS_API_KEY = os.getenv("ASAAS_API_KEY", "").strip()
ASAAS_AMBIENTE = os.getenv("ASAAS_AMBIENTE", "sandbox").strip().lower()  # sandbox ou producao
ASAAS_URL = os.getenv("ASAAS_URL", "").rstrip("/") or (
    "https://api.asaas.com/v3" if ASAAS_AMBIENTE == "producao" else "https://api-sandbox.asaas.com/v3")
ASAAS_WEBHOOK_TOKEN = os.getenv("ASAAS_WEBHOOK_TOKEN", "").strip()  # o mesmo cadastrado no webhook do Asaas
ASSINATURA_TESTE_DIAS = int(os.getenv("ASSINATURA_TESTE_DIAS", "14"))
ASSINATURA_TOLERANCIA_DIAS = int(os.getenv("ASSINATURA_TOLERANCIA_DIAS", "10"))  # atraso tolerado antes do bloqueio
