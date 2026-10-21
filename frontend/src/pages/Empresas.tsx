import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { LinkGerado } from "../components/LinkGerado";
import { api } from "../lib/api";
import { data, PLANO_ROTULO } from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { EmpresaResumo, Perfil, Plano } from "../lib/tipos";

const PLANOS: Plano[] = ["basico", "profissional", "fabrica"];
const VAZIA = { nome: "", cnpj: "", plano: "basico" as Plano, dono_nome: "", dono_email: "" };

/** Área do administrador do LajeCAD: fábricas clientes. */
export function Empresas() {
  const navegar = useNavigate();
  const { entrar } = useSessao();
  const [lista, setLista] = useState<EmpresaResumo[] | null>(null);
  const [nova, setNova] = useState(VAZIA);
  const [link, setLink] = useState<{ token: string; nome: string } | null>(null);
  const [erro, setErro] = useState("");
  const [busca, setBusca] = useState("");

  const carregar = () => api.get<EmpresaResumo[]>("/api/admin/empresas").then(setLista);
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
      const r = await api.post<{ token: string }>("/api/admin/empresas", nova);
      setLink({ token: r.token, nome: nova.dono_nome });
      setNova(VAZIA);
    });
  };

  async function acessar(e: EmpresaResumo) {
    await entrar(await api.post<{ token: string } & Perfil>(`/api/admin/empresas/${e.id}/acessar`));
    navegar("/");
  }

  const campo = (k: keyof typeof VAZIA) => (ev: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setNova({ ...nova, [k]: ev.target.value });

  const termo = busca.trim().toLowerCase();
  const visiveis = (lista ?? []).filter((e) => !termo || `${e.nome} ${e.cnpj}`.toLowerCase().includes(termo));
  const ativas = (lista ?? []).filter((e) => e.ativa);

  return (
    <>
      <header className="topo">
        <div>
          <h1>Empresas</h1>
          <p className="sub">Fábricas clientes do LajeCAD</p>
        </div>
      </header>

      <section className="indicadores">
        <div className="indicador"><span>Fábricas ativas</span><strong>{ativas.length}</strong></div>
        {PLANOS.map((p) => (
          <div className="indicador" key={p}>
            <span>Plano {PLANO_ROTULO[p]}</span>
            <strong>{ativas.filter((e) => e.plano === p).length}</strong>
          </div>
        ))}
      </section>

      {erro && <p className="erro bloco-erro">{erro}</p>}
      {link && <LinkGerado token={link.token} tipo="convite" nome={link.nome} aoFechar={() => setLink(null)} />}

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
                <tr><th>Fábrica</th><th>Plano</th><th className="dir">Usuários</th><th className="dir">Orçamentos</th><th>Desde</th><th>Situação</th><th /></tr>
              </thead>
              <tbody>
                {visiveis.map((e) => (
                  <tr key={e.id} className={e.ativa ? "" : "inativo"}>
                    <td><strong>{e.nome}</strong>{e.cnpj && <span className="sub mono"> {e.cnpj}</span>}</td>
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
                    <td className="dir mono">{e.usuarios}</td>
                    <td className="dir mono">{e.orcamentos}</td>
                    <td>{data(e.criado_em)}</td>
                    <td><span className={`selo ${e.ativa ? "aprovado" : "perdido"}`}>{e.ativa ? "Ativa" : "Suspensa"}</span></td>
                    <td className="acoes-linha">
                      <button className="pequeno" onClick={() => acessar(e)}>Acessar</button>
                      <button
                        className={`pequeno${e.ativa ? " perigo" : ""}`}
                        onClick={() => acao(() => api.patch(`/api/admin/empresas/${e.id}`, { ativa: !e.ativa }))}
                      >
                        {e.ativa ? "Suspender" : "Reativar"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
