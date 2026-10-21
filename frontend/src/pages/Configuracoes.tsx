import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { useSessao } from "../lib/sessao";
import type { Configuracao } from "../lib/tipos";

type Secao = keyof Configuracao;

const ROTULOS: Record<Secao, { titulo: string; campos: Record<string, string> }> = {
  fabrica: {
    titulo: "Dados da fábrica (aparecem na proposta)",
    campos: { nome: "Nome", cnpj: "CNPJ", telefone: "Telefone", email: "E-mail", cidade: "Cidade" },
  },
  precos: {
    titulo: "Preços gerais",
    campos: { concreto_m3: "Concreto (R$/m³)", tela_painel: "Tela soldada (R$/painel)", escora_un: "Escora (R$/un)", frete_km: "Frete (R$/km)" },
  },
  calculo: {
    titulo: "Parâmetros de cálculo",
    campos: {
      apoio_m: "Apoio da vigota em cada lado (m)",
      arredondamento_m: "Arredondar comprimento a cada (m)",
      vao_nervura_m: "Nervura de travamento acima de (m)",
      esp_linhas_escora_m: "Espaço entre linhas de escora (m)",
      esp_escoras_m: "Espaço entre escoras (m)",
      area_painel_tela_m2: "Área do painel de tela (m²)",
      transpasse_tela: "Transpasse da tela (fração)",
    },
  },
  comercial: {
    titulo: "Comercial",
    campos: { margem_padrao: "Margem padrão (%)", validade_dias: "Validade da proposta (dias)", condicoes: "Condições de pagamento", observacoes: "Observações" },
  },
};

export function Configuracoes() {
  const pode = useSessao().pode("config.editar");
  const [cfg, setCfg] = useState<Configuracao | null>(null);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    api.get<Configuracao>("/api/configuracao").then(setCfg);
  }, []);

  if (!cfg) return <p className="carregando">Carregando…</p>;

  function alterar(secao: Secao, campo: string, valor: string) {
    const atual = (cfg![secao] as Record<string, unknown>)[campo];
    const novo = typeof atual === "number" ? Number(valor) : valor;
    setCfg({ ...cfg!, [secao]: { ...cfg![secao], [campo]: novo } });
    setMsg("");
  }

  async function salvar(e: React.FormEvent) {
    e.preventDefault();
    setCfg(await api.put<Configuracao>("/api/configuracao", cfg));
    setMsg("Configurações salvas.");
  }

  return (
    <form onSubmit={salvar}>
      <header className="topo">
        <div>
          <h1>Configurações</h1>
          <p className="sub">
            {pode ? "Dados da fábrica, preços gerais e regras de cálculo." : "Só o dono e o gerente alteram as configurações."}
          </p>
        </div>
        {pode && <button className="primario">Salvar</button>}
      </header>
      {msg && <p className="sucesso">{msg}</p>}
      {(Object.keys(ROTULOS) as Secao[]).map((secao) => (
        <section key={secao} className="bloco formulario">
          <h2>{ROTULOS[secao].titulo}</h2>
          <div className="grade-2">
            {Object.entries(ROTULOS[secao].campos).map(([campo, rotulo]) => {
              const valor = (cfg[secao] as Record<string, unknown>)[campo];
              const longo = campo === "condicoes" || campo === "observacoes";
              return (
                <label key={campo} className={longo ? "largo" : ""}>
                  {rotulo}
                  {longo ? (
                    <textarea id={`${secao}-${campo}`} rows={3} readOnly={!pode} value={String(valor ?? "")} onChange={(e) => alterar(secao, campo, e.target.value)} />
                  ) : (
                    <input
                      id={`${secao}-${campo}`}
                      type={typeof valor === "number" ? "number" : "text"}
                      step="any"
                      readOnly={!pode}
                      value={String(valor ?? "")}
                      onChange={(e) => alterar(secao, campo, e.target.value)}
                    />
                  )}
                </label>
              );
            })}
          </div>
        </section>
      ))}
    </form>
  );
}
