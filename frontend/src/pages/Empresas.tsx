import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { LinkGerado } from "../components/LinkGerado";
import { api } from "../lib/api";
import { ASSINATURA_ROTULO, brl, data, dataCurta, dataHora, PLANO_ROTULO } from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { EmpresaResumo, Perfil, Plano } from "../lib/tipos";
import { BotaoConfirmar } from "../components/BotaoConfirmar";

const PLANOS: Plano[] = ["basico", "profissional", "fabrica"];
const VAZIA = { nome: "", cnpj: "", plano: "basico" as Plano, dono_nome: "", dono_email: "", isenta: false };

/** Data daqui a `dias` dias, no formato do <input type="date">. */
function daquiA(dias: number) {
  const d = new Date();
  d.setDate(d.getDate() + dias);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** Área do administrador do LajeCAD: fábricas clientes. */
export function Empresas() {
  const navegar = useNavigate();
  const { entrar } = useSessao();
  const [lista, setLista] = useState<EmpresaResumo[] | null>(null);
  const [nova, setNova] = useState(VAZIA);
  const [link, setLink] = useState<{ token: string; nome: string; enviadoPara: string | null } | null>(null);
  const [erro, setErro] = useState("");
  const [busca, setBusca] = useState("");

  const carregar = () => api.get<EmpresaResumo[]>("/api/admin/empresas").then(setLista).catch((e) => setErro(e.message));
  useEffect(() => {
    carregar();
  }, []);

  async function acao(fn: () => Promise<unknown>) {
    setErro("");
    try {
      await fn();
      await carregar();
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  const criar = (e: React.FormEvent) => {
    e.preventDefault();
    acao(async () => {
      const r = await api.post<{ token: string; email_enviado: boolean; dono_email: string }>("/api/admin/empresas", nova);
      setLink({ token: r.token, nome: nova.dono_nome, enviadoPara: r.email_enviado ? r.dono_email : null });
      setNova(VAZIA);
    });
  };

  async function acessar(e: EmpresaResumo) {
    await entrar(await api.post<{ token: string } & Perfil>(`/api/admin/empresas/${e.id}/acessar`));
    navegar("/");
  }

  const campo = (k: "nome" | "cnpj" | "plano" | "dono_nome" | "dono_email") => (ev: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setNova({ ...nova, [k]: ev.target.value });

  const termo = busca.trim().toLowerCase();
  const visiveis = (lista ?? []).filter((e) => !termo || `${e.nome} ${e.cnpj}`.toLowerCase().includes(termo));
  const ativas = (lista ?? []).filter((e) => e.ativa);
  const mrr = ativas.reduce((t, e) => t + e.assinatura.valor, 0);
  const emTeste = ativas.filter((e) => e.assinatura.status === "teste").length;

  return (
    <>
      <header className="topo">
        <div>
          <h1>Empresas</h1>
          <p className="sub">Fábricas clientes do LajeCAD</p>
        </div>
      </header>

      <section className="indicadores">
        <div className="indicador"><span>Fábricas ativas</span><strong>{ativas.length}</strong><small>{emTeste} em teste</small></div>
        <div className="indicador"><span>Receita mensal (assinaturas pagantes)</span><strong>{brl(mrr)}</strong></div>
        {PLANOS.map((p) => (
          <div className="indicador" key={p}>
            <span>Plano {PLANO_ROTULO[p]}</span>
            <strong>{ativas.filter((e) => e.plano === p).length}</strong>
          </div>
        ))}
      </section>

      {erro && <p className="erro bloco-erro">{erro}</p>}
      {link && <LinkGerado token={link.token} tipo="convite" nome={link.nome} enviadoPara={link.enviadoPara} aoFechar={() => setLink(null)} />}

      <section className="bloco">
        <h2>Nova fábrica</h2>
        <form className="form-empresa" onSubmit={criar}>
          <label>Nome da fábrica *<input id="emp-nome" required minLength={2} value={nova.nome} onChange={campo("nome")} /></label>
          <label>CNPJ<input id="emp-cnpj" value={nova.cnpj} onChange={campo("cnpj")} /></label>
          <label>
            Plano
            <select id="emp-plano" value={nova.plano} onChange={campo("plano")}>
              {PLANOS.map((p) => <option key={p} value={p}>{PLANO_ROTULO[p]}</option>)}
            </select>
          </label>
          <label>Nome do dono *<input id="emp-dono" required value={nova.dono_nome} onChange={campo("dono_nome")} /></label>
          <label>E-mail do dono *<input id="emp-email" type="email" required value={nova.dono_email} onChange={campo("dono_email")} /></label>
          <label className="check">
            <input id="emp-isenta" type="checkbox" checked={nova.isenta} onChange={(ev) => setNova({ ...nova, isenta: ev.target.checked })} />
            Isenta de mensalidade (sem teste e sem cobrança)
          </label>
          <button className="primario">Criar e gerar convite</button>
        </form>
      </section>

      <section className="bloco">
        <div className="filtros">
          <h2>Clientes</h2>
          <input id="busca-empresas" type="search" placeholder="Buscar por nome ou CNPJ" value={busca} onChange={(e) => setBusca(e.target.value)} />
        </div>
        {!lista ? (
          <p className="carregando">Carregando…</p>
        ) : visiveis.length === 0 ? (
          <p className="vazio">Nenhuma fábrica cadastrada ainda. Crie a primeira no formulário acima.</p>
        ) : (
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead>
                <tr><th>Fábrica</th><th>Plano</th><th className="dir">Usuários</th><th className="dir">Orçamentos</th><th>Desde</th><th>Assinatura</th><th>Situação</th><th /></tr>
              </thead>
              <tbody>
                {visiveis.map((e) => (
                  <tr key={e.id} className={e.ativa ? "" : "inativo"}>
                    <td><strong>{e.nome}</strong>{e.cnpj && <span className="sub num"> {e.cnpj}</span>}</td>
                    <td>
                      <select
                        id={`plano-${e.id}`}
                        aria-label={`Plano de ${e.nome}`}
                        value={e.plano}
                        onChange={(ev) => acao(() => api.patch(`/api/admin/empresas/${e.id}`, { plano: ev.target.value }))}
                      >
                        {PLANOS.map((p) => <option key={p} value={p}>{PLANO_ROTULO[p]}</option>)}
                      </select>
                    </td>
                    <td className="dir num">{e.usuarios}</td>
                    <td className="dir num">{e.orcamentos}</td>
                    <td>{data(e.criado_em)}</td>
                    <td>
                      <span className={`selo assinatura-${e.assinatura.status}`}>{ASSINATURA_ROTULO[e.assinatura.status]}</span>
                      {e.assinatura.status === "teste" && e.assinatura.teste_ate && <span className="sub"> até {dataCurta(e.assinatura.teste_ate)}</span>}
                      {e.assinatura.valor > 0 && <span className="sub num"> {brl(e.assinatura.valor)}</span>}
                      {!e.assinatura.liberada && <span className="sub"> · só leitura</span>}
                    </td>
                    <td><span className={`selo ${e.ativa ? "aprovado" : "perdido"}`}>{e.ativa ? "Ativa" : "Suspensa"}</span></td>
                    <td className="acoes-linha">
                      <button className="pequeno" onClick={() => acao(() => acessar(e))}>Acessar</button>
                      {e.assinatura.status !== "isenta" && !e.assinatura.tem_assinatura && (
                        <button className="pequeno" title="Mais 7 dias de teste, a partir de hoje"
                          onClick={() => acao(() => api.patch(`/api/admin/empresas/${e.id}`, { assinatura: "teste", teste_ate: daquiA(7) }))}>
                          +7 dias de teste
                        </button>
                      )}
                      {e.assinatura.status !== "isenta" && (
                        <BotaoConfirmar pequeno rotulo="Isentar" pergunta={`Isentar ${e.nome} da mensalidade?`} confirmar="Sim, isentar"
                          aoConfirmar={() => acao(() => api.patch(`/api/admin/empresas/${e.id}`, { assinatura: "isenta" }))} />
                      )}
                      {e.ativa ? (
                        <BotaoConfirmar pequeno rotulo="Suspender" pergunta={`Suspender ${e.nome}? Todos perdem o acesso.`} confirmar="Sim, suspender"
                          aoConfirmar={() => acao(() => api.patch(`/api/admin/empresas/${e.id}`, { ativa: false }))} />
                      ) : (
                        <button className="pequeno" onClick={() => acao(() => api.patch(`/api/admin/empresas/${e.id}`, { ativa: true }))}>Reativar</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <Backups />
    </>
  );
}

interface Backup {
  nome: string;
  tamanho: number;
  criado_em: string;
}

const tamanho = (bytes: number) =>
  bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} MB`;

/** Cópias do banco inteiro: as automáticas (uma por dia) e o botão para fazer uma agora e baixar. */
function Backups() {
  const [info, setInfo] = useState<{ automatico: boolean; dias: number; arquivos: Backup[] } | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");

  const carregar = () => api.get<typeof info>("/api/admin/backups").then(setInfo).catch((e) => setErro(e.message));
  useEffect(() => {
    carregar();
  }, []);

  async function baixar(nome: string) {
    setErro("");
    try {
      await api.baixar(`/api/admin/backups/${nome}`, nome);
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  async function fazerAgora() {
    setOcupado(true);
    setErro("");
    try {
      const novo = await api.post<Backup>("/api/admin/backups");
      await carregar();
      await baixar(novo.nome);
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setOcupado(false);
    }
  }

  return (
    <section className="bloco" id="backups">
      <div className="filtros">
        <div>
          <h2>Backups do banco</h2>
          <p className="sub">
            {info?.automatico
              ? `Uma cópia automática por dia, guardando as últimas ${info.dias}. Baixe uma de vez em quando e guarde fora do servidor.`
              : "Cópia automática desligada (BACKUP_AUTOMATICO=false)."}
          </p>
        </div>
        <button className="primario" disabled={ocupado} onClick={fazerAgora}>{ocupado ? "Gerando…" : "Fazer backup agora e baixar"}</button>
      </div>
      {erro && <p className="erro">{erro}</p>}
      {info && info.arquivos.length === 0 ? (
        <p className="vazio-mini">Nenhuma cópia ainda.</p>
      ) : (
        <div className="tabela-rolagem">
          <table className="tabela compacta">
            <thead><tr><th>Cópia</th><th>Feita em</th><th className="dir">Tamanho</th><th /></tr></thead>
            <tbody>
              {info?.arquivos.map((b) => (
                <tr key={b.nome}>
                  <td className="num">{b.nome}</td>
                  <td>{dataHora(b.criado_em)}</td>
                  <td className="dir num">{tamanho(b.tamanho)}</td>
                  <td className="dir"><button className="pequeno" onClick={() => baixar(b.nome)}>Baixar</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
