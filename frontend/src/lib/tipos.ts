export type Ponto = [number, number];

export interface Ambiente {
  id: string;
  nome: string;
  area_m2: number;
  pontos: Ponto[];
  /** false quando o nome é só "Ambiente N" (nenhum texto dentro); ausente em orçamentos antigos */
  com_nome?: boolean;
}

export interface Planta {
  escala_m: number;
  limites: [number, number, number, number];
  linhas: [Ponto, Ponto][];
  textos: { texto: string; x: number; y: number }[];
  ambientes: Ambiente[];
  avisos: string[];
}

export interface Sistema {
  id: number;
  nome: string;
  altura_cm: number;
  enchimento: string;
  intereixo_m: number;
  comp_bloco_m: number;
  consumo_concreto_m3m2: number;
  vao_max_m: number;
  preco_vigota_m: number;
  preco_bloco_un: number;
  peso_vigota_kg_m: number;
  peso_bloco_kg: number;
  ativo: number;
}

export type Direcao = "auto" | "x" | "y";

export interface Vigota {
  vao_m: number;
  comprimento_m: number;
  p1: Ponto;
  p2: Ponto;
}

export interface Quantitativos {
  vigotas_un: number;
  vigotas_ml: number;
  blocos_un: number;
  concreto_m3: number;
  tela_paineis: number;
  escoras_un: number;
}

export interface PainelPaginado {
  id: string;
  nome: string;
  pontos: Ponto[];
  sistema_id: number;
  direcao: Direcao;
  resultado: {
    angulo_graus: number;
    area_m2: number;
    vao_maximo_m: number;
    vigotas: Vigota[];
    quantitativos: Quantitativos;
    avisos: string[];
  };
}

export interface LinhaProducao {
  sistema_id: number;
  comprimento_m: number;
  quantidade: number;
}

export interface Paginacao {
  paineis: PainelPaginado[];
  producao: LinhaProducao[];
}

export interface Configuracao {
  fabrica: { nome: string; cnpj: string; telefone: string; email: string; cidade: string };
  calculo: {
    apoio_m: number;
    arredondamento_m: number;
    vao_nervura_m: number;
    esp_linhas_escora_m: number;
    esp_escoras_m: number;
    area_painel_tela_m2: number;
    transpasse_tela: number;
    peso_tela_painel_kg: number;
    peso_escora_kg: number;
  };
  precos: { concreto_m3: number; tela_painel: number; escora_un: number; frete_km: number };
  comercial: { margem_padrao: number; validade_dias: number; condicoes: string; observacoes: string };
  adicionais?: ItemCatalogo[];
  logo_url?: string | null;
}

export type Status = "rascunho" | "enviado" | "aprovado" | "perdido";

export interface OrcamentoResumo {
  id: number;
  numero: number;
  autor: string | null;
  cliente: string;
  cliente_id?: number | null;
  obra: string;
  cidade: string;
  telefone: string;
  status: Status;
  area_m2: number;
  total: number;
  criado_em: string;
  atualizado_em: string;
}

export interface ItemOrcamento {
  descricao: string;
  quantidade: number;
  unidade: string;
  preco: number;
  total: number;
}

export interface OpcoesOrcamento {
  incluir_concreto: boolean;
  incluir_tela: boolean;
  incluir_escoras: boolean;
  distancia_km: number;
  margem_pct: number;
  desconto_pct: number;
  /** Itens marcados do catálogo da fábrica e itens avulsos (ausente em orçamentos antigos). */
  adicionais?: ItemAdicional[];
}

/** Item do catálogo da fábrica (Configurações › Itens adicionais). */
export interface ItemCatalogo {
  id: string;
  nome: string;
  unidade: string;
  preco: number;
  pergunta: string;
  calculo: "manual" | "por_m2";
  fator: number;
  ativo: boolean;
}

/** Item adicional no orçamento. Com `fator`, a quantidade acompanha a área (área × fator). */
export interface ItemAdicional {
  id: string;
  catalogo_id?: string;
  descricao: string;
  unidade: string;
  preco: number;
  quantidade: number;
  fator?: number;
}

export interface Comodo {
  id: string;
  nome: string;
  vao_m: number;
  largura_m: number;
  sistema_id: number;
}

export interface DadosOrcamento {
  tipo?: "rapido" | "planta";
  planta: Planta | null;
  comodos?: Comodo[];
  paginacao: Paginacao;
  sistemas: Sistema[];
  opcoes: OpcoesOrcamento;
  itens: ItemOrcamento[];
  subtotal: number;
  config: Configuracao;
}

export interface OrcamentoCompleto extends OrcamentoResumo {
  dados: DadosOrcamento;
  situacao: SituacaoOrcamento;
}

export type StatusProjeto = "emitido" | "em_producao" | "produzido" | "entregue" | "cancelado";

export interface ProjetoResumo {
  id: number;
  numero: number;
  status: StatusProjeto;
  area_m2: number;
  orcamento_id: number;
  orcamento_numero: number;
  cliente: string;
  obra: string;
  ambientes: number;
  autor: string | null;
  observacoes: string;
  criado_em: string;
  status_em: string;
}

export interface SituacaoOrcamento {
  area_emitida_m2: number;
  saldo_m2: number;
  ambientes_restantes: number;
  paineis_emitidos: Record<string, number>;
  projetos: ProjetoResumo[];
}

export interface ProjetoCompleto extends ProjetoResumo {
  entrega?: { id: number; numero: number; status: StatusEntrega; data: string } | null;
  dados: {
    tipo: "rapido" | "planta";
    orcamento: { id: number; numero: number; cliente: string; obra: string; cidade: string; telefone: string };
    planta: Planta | null;
    comodos: Comodo[];
    sistemas: Sistema[];
    paineis: PainelPaginado[];
    producao: LinhaProducao[];
    quantitativos: Quantitativos;
    avisos: string[];
    config: { fabrica: Configuracao["fabrica"]; logo_url: string | null };
  };
}

export interface Cota {
  plano: Plano;
  limite: number | null;
  usados: number;
  restantes: number | null;
}

export type Papel = "dono" | "gerente" | "vendedor" | "visualizador";

export interface Perfil {
  usuario: { id: number; nome: string; email: string; papel: Papel | "superadmin"; superadmin: boolean };
  empresa: { id: number; nome: string; plano: Plano; assinatura: SituacaoAssinatura } | null;
  permissoes: string[];
}

export type StatusAssinatura = "teste" | "ativa" | "atrasada" | "pendente" | "cancelada" | "isenta";

export interface SituacaoAssinatura {
  status: StatusAssinatura;
  /** falso = modo só leitura */
  liberada: boolean;
  aviso: string | null;
  dias_restantes: number | null;
  plano: Plano;
  valor: number | null;
  teste_ate: string | null;
  tem_assinatura: boolean;
}

export interface PlanoAssinatura {
  id: Plano;
  nome: string;
  valor: number;
  usuarios: number | null;
  projetos_mes: number | null;
}

export interface Fatura {
  id: string;
  vencimento: string;
  valor: number;
  status: string;
  link: string | null;
  forma: string;
}

export interface DadosAssinatura {
  situacao: SituacaoAssinatura;
  planos: PlanoAssinatura[];
  faturas: Fatura[];
  erro_faturas: string | null;
  cobranca_disponivel: boolean;
  cpf_cnpj: string;
  tolerancia_dias: number;
}

export type Plano = "basico" | "profissional" | "fabrica";

export interface UsuarioResumo {
  id: number;
  nome: string;
  email: string;
  papel: Papel;
  ativo: boolean;
  pendente: boolean;
  ultimo_acesso: string | null;
  criado_em: string;
}

export interface EmpresaResumo {
  id: number;
  nome: string;
  cnpj: string;
  plano: Plano;
  ativa: boolean;
  criado_em: string;
  usuarios: number;
  orcamentos: number;
  assinatura: { status: StatusAssinatura; liberada: boolean; teste_ate: string | null; valor: number; tem_assinatura: boolean };
}

export interface DadosPainel {
  periodo: { dias: number; inicio: string; agrupamento: "semana" | "mes" };
  kpis: {
    orcado: number;
    orcado_ant: number;
    orcamentos: number;
    orcamentos_ant: number;
    vendido: number;
    vendido_ant: number;
    aprovados: number;
    m2_vendido: number;
    decididos: number;
    conversao: number | null;
    ticket_medio: number | null;
    preco_m2: number | null;
  };
  serie: { rotulo: string; inicio: string; orcado: number; vendido: number }[];
  vendedores: { nome: string; orcamentos: number; aprovados: number; perdidos: number; vendido: number; conversao: number | null }[];
  sistemas: { nome: string; area_m2: number; vigotas_ml: number }[];
  producao: { nome: string; total_un: number; total_ml: number; linhas: { comprimento_m: number; quantidade: number }[] }[];
  followup: { id: number; numero: number; cliente: string; telefone: string; total: number; dias: number }[];
  tecnico: {
    projetos: number;
    ambientes: number;
    area_media_m2: number | null;
    vao_max_m: number | null;
    com_avisos: number;
    projetos_emitidos: number;
    ofs_abertas: number;
    saldo_m2: number;
  };
  cota: Cota;
  logistica: {
    hoje: number;
    atrasadas: number;
    a_programar: number;
    proximas: {
      id: number;
      numero: number;
      data: string;
      periodo: Periodo;
      status: StatusEntrega;
      cliente: string;
      cidade: string;
      veiculo: string | null;
      motorista: string | null;
      peso_kg: number;
    }[];
  };
  avisos: { id: number; numero: number; cliente: string; avisos: string[]; total_avisos: number }[];
  recentes: {
    id: number;
    numero: number;
    cliente: string;
    obra: string;
    status: Status;
    area_m2: number;
    total: number;
    ambientes: number;
    sistemas: string[];
    vao_max_m: number | null;
    criado_em: string;
  }[];
}

export interface Veiculo {
  id: number;
  nome: string;
  placa: string;
  tipo: string;
  capacidade_kg: number;
  ativo: boolean;
}

export interface MembroEquipe {
  id: number;
  nome: string;
  funcao: "motorista" | "ajudante";
  telefone: string;
  ativo: boolean;
}

export type StatusEntrega = "programada" | "em_rota" | "entregue" | "cancelada";
export type Periodo = "manha" | "tarde" | "noite" | "sabado";

export interface Endereco {
  cep: string;
  logradouro: string;
  numero: string;
  bairro: string;
  cidade: string;
  complemento: string;
}

export interface ItemCarga {
  projeto_id: number;
  projeto_numero: number;
  categoria: "vigotas" | "blocos" | "tela" | "escoras";
  descricao: string;
  quantidade: number;
  unidade: string;
  peso_kg: number;
}

export interface Levar {
  blocos: boolean;
  tela: boolean;
  escoras: boolean;
}

export interface EntregaResumo {
  id: number;
  numero: number;
  status: StatusEntrega;
  data: string;
  periodo: Periodo;
  veiculo_id: number | null;
  motorista_id: number | null;
  ajudantes: number[];
  endereco: Endereco;
  contato_nome: string;
  contato_telefone: string;
  levar: Levar;
  peso_kg: number;
  area_m2: number;
  observacoes: string;
  recebido_por: string;
  cliente: string;
  obra: string;
  projetos: { id: number; numero: number; status: StatusProjeto; area_m2: number; orcamento_id: number }[];
  veiculo: Veiculo | null;
  motorista: MembroEquipe | null;
  ajudantes_nomes: string[];
  criado_em: string;
  status_em: string;
  entregue_em: string | null;
}

export interface EntregaCompleta extends EntregaResumo {
  itens: ItemCarga[];
  autor: string | null;
  fabrica: Configuracao["fabrica"];
  logo_url: string | null;
}

export interface ProjetoAProgramar {
  id: number;
  numero: number;
  status: StatusProjeto;
  area_m2: number;
  peso_kg: number;
  cliente: string;
  obra: string;
  cidade: string;
  telefone: string;
  orcamento_id: number;
  criado_em: string;
}

export interface PreviaCarga {
  itens: ItemCarga[];
  peso_kg: number;
  area_m2: number;
  avisos: string[];
}

export interface Cliente {
  id: number;
  nome: string;
  telefone: string;
  email: string;
  cidade: string;
  observacoes: string;
  criado_em: string;
}

export interface ClienteResumo extends Cliente {
  orcamentos: number;
  vendido: number;
  ultimo_orcamento: string | null;
}

export interface ClienteCompleto extends Cliente {
  resumo: { orcamentos: number; aprovados: number; vendido: number; area_vendida_m2: number };
  orcamentos: { id: number; numero: number; obra: string; status: Status; area_m2: number; total: number; criado_em: string }[];
  projetos: { id: number; numero: number; orcamento_id: number; status: StatusProjeto; area_m2: number; criado_em: string }[];
  entregas: { id: number; numero: number; status: StatusEntrega; data: string; peso_kg: number }[];
}

/** Dados do cliente digitados no orçamento; cliente_id quando foi escolhido na lista de clientes. */
export interface ClienteDoOrcamento {
  cliente: string;
  obra: string;
  cidade: string;
  telefone: string;
  cliente_id?: number | null;
}

export interface Evento {
  id: number;
  entidade: "orcamento" | "projeto" | "entrega" | "cliente" | "usuario" | "sistema" | "configuracao" | "assinatura";
  entidade_id: number | null;
  acao: string;
  resumo: string;
  usuario: string;
  criado_em: string;
}
