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

export const ASSINATURA_ROTULO: Record<string, string> = {
  teste: "Teste grátis",
  ativa: "Ativa",
  atrasada: "Em atraso",
  pendente: "Aguardando 1º pagamento",
  cancelada: "Cancelada",
  isenta: "Isenta",
};

/** Situação de uma fatura do Asaas. */
export const FATURA_ROTULO: Record<string, string> = {
  PENDING: "Aguardando pagamento",
  OVERDUE: "Vencida",
  RECEIVED: "Paga",
  CONFIRMED: "Paga",
  RECEIVED_IN_CASH: "Paga",
  REFUNDED: "Estornada",
  REFUND_REQUESTED: "Estorno pedido",
  CHARGEBACK_REQUESTED: "Contestada",
  AWAITING_RISK_ANALYSIS: "Em análise",
};

export const numeroOrcamento = (n: number) => `#${String(n).padStart(4, "0")}`;
export const numeroProjeto = (n: number) => `P-${String(n).padStart(4, "0")}`;

export const STATUS_PROJETO: Record<string, string> = {
  emitido: "Emitido",
  em_producao: "Em produção",
  produzido: "Produzido",
  entregue: "Entregue",
  cancelado: "Cancelado",
};

export const numeroEntrega = (n: number) => `E-${String(n).padStart(4, "0")}`;

export const STATUS_ENTREGA: Record<string, string> = {
  programada: "Programada",
  em_rota: "Em rota",
  entregue: "Entregue",
  cancelada: "Cancelada",
};

export const PERIODO_ROTULO: Record<string, string> = { manha: "Manhã", tarde: "Tarde", noite: "Noturna", sabado: "Sábado" };

/** Peso em kg; acima de 1.000 kg mostra em toneladas. */
export const peso = (kg: number) =>
  kg >= 1000 ? `${(kg / 1000).toLocaleString("pt-BR", { maximumFractionDigits: 2 })} t` : `${Math.round(kg).toLocaleString("pt-BR")} kg`;

/** "Hoje", "Amanhã", ou dia da semana e data, para agrupar a agenda. */
export function diaAgenda(iso: string): string {
  const [a, m, d] = iso.split("-").map(Number);
  const dia = new Date(a, m - 1, d);
  const hoje = new Date();
  hoje.setHours(0, 0, 0, 0);
  const dif = Math.round((dia.getTime() - hoje.getTime()) / 86400000);
  if (dif === 0) return "Hoje";
  if (dif === 1) return "Amanhã";
  if (dif === -1) return "Ontem";
  const texto = dia.toLocaleDateString("pt-BR", { weekday: "long", day: "2-digit", month: "2-digit" });
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

export const dataCurta = (iso: string) => {
  const [a, m, d] = iso.split("-");
  return `${d}/${m}/${a}`;
};

export function enderecoEmLinha(e: { logradouro?: string; numero?: string; bairro?: string; cidade?: string }) {
  return [e.logradouro && `${e.logradouro}${e.numero ? `, ${e.numero}` : ""}`, e.bairro, e.cidade].filter(Boolean).join(" · ");
}

export const dataHora = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "Nunca";

// Cores das lajes na planta, uma por sistema
const PALETA = ["#2f6fd0", "#c2571a", "#2c8a5b", "#8a4fc2", "#b8902a", "#c23d63"];
export const corSistema = (id: number) => PALETA[(id - 1) % PALETA.length];
