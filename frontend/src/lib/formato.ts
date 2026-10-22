const moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

export const brl = (v: number) => moeda.format(v || 0);

/** Valor em reais compacto para eixos e destaques: R$ 950, R$ 8,5 mil, R$ 23 mil, R$ 1,2 mi. */
export function brlCompacto(v: number) {
  const a = Math.abs(v || 0);
  if (a >= 1e6) return `R$ ${(v / 1e6).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} mi`;
  if (a >= 1e3) return `R$ ${(v / 1e3).toLocaleString("pt-BR", { maximumFractionDigits: a < 1e4 ? 1 : 0 })} mil`;
  return `R$ ${Math.round(v || 0)}`;
}

export const pct = (v: number | null) => (v === null ? "—" : `${(v * 100).toLocaleString("pt-BR", { maximumFractionDigits: 0 })}%`);

export const num = (v: number, casas = 2) =>
  (v || 0).toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });

export const data = (iso: string) => new Date(iso).toLocaleDateString("pt-BR");

export const STATUS_ROTULO: Record<string, string> = {
  rascunho: "Rascunho",
  enviado: "Enviado",
  aprovado: "Aprovado",
  perdido: "Perdido",
};

export const PAPEL_ROTULO: Record<string, string> = {
  dono: "Dono",
  gerente: "Gerente",
  vendedor: "Vendedor",
  visualizador: "Visualizador",
  superadmin: "Administrador LajeCAD",
};

export const PAPEL_DESCRICAO: Record<string, string> = {
  dono: "Tudo, inclusive usuários",
  gerente: "Orçamentos, preços e configurações",
  vendedor: "Cria e envia orçamentos",
  visualizador: "Só consulta",
};

export const PLANO_ROTULO: Record<string, string> = { basico: "Básico", profissional: "Profissional", fabrica: "Fábrica" };

export const numeroOrcamento = (n: number) => `#${String(n).padStart(4, "0")}`;
export const numeroProjeto = (n: number) => `P-${String(n).padStart(4, "0")}`;

export const STATUS_PROJETO: Record<string, string> = {
  emitido: "Emitido",
  em_producao: "Em produção",
  produzido: "Produzido",
  cancelado: "Cancelado",
};

export const dataHora = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "Nunca";

// Cores das lajes na planta, uma por sistema
const PALETA = ["#2f6fd0", "#c2571a", "#2c8a5b", "#8a4fc2", "#b8902a", "#c23d63"];
export const corSistema = (id: number) => PALETA[(id - 1) % PALETA.length];
