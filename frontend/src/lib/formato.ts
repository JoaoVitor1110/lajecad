const moeda = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });

export const brl = (v: number) => moeda.format(v || 0);

export const num = (v: number, casas = 2) =>
  (v || 0).toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });

export const data = (iso: string) => new Date(iso).toLocaleDateString("pt-BR");

export const STATUS_ROTULO: Record<string, string> = {
  rascunho: "Rascunho",
  enviado: "Enviado",
  aprovado: "Aprovado",
  perdido: "Perdido",
};

// Cores das lajes na planta, uma por sistema
const PALETA = ["#2f6fd0", "#c2571a", "#2c8a5b", "#8a4fc2", "#b8902a", "#c23d63"];
export const corSistema = (id: number) => PALETA[(id - 1) % PALETA.length];
