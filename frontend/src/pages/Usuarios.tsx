import { useEffect, useState } from "react";
import { LinkGerado } from "../components/LinkGerado";
import { api } from "../lib/api";
import { dataHora, PAPEL_DESCRICAO, PAPEL_ROTULO, PLANO_ROTULO } from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { Papel, UsuarioResumo } from "../lib/tipos";
import { BotaoConfirmar } from "../components/BotaoConfirmar";

const PAPEIS: Papel[] = ["dono", "gerente", "vendedor", "visualizador"];

interface Lista {
  usuarios: UsuarioResumo[];
  plano: string;
  limite: number | null;
  ativos: number;
}

export function Usuarios() {
  const { perfil } = useSessao();
  const [lista, setLista] = useState<Lista | null>(null);
  const [novo, setNovo] = useState({ nome: "", email: "", papel: "vendedor" as Papel });
  const [link, setLink] = useState<{ token: string; tipo: "convite" | "redefinicao"; nome: string; enviadoPara: string | null } | null>(null);
  const [erro, setErro] = useState("");

  const carregar = () => api.get<Lista>("/api/usuarios").then(setLista).catch((e) => setErro(e.message));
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

  const convidar = (e: React.FormEvent) => {
    e.preventDefault();
    acao(async () => {
      const r = await api.post<{ token: string; usuario: UsuarioResumo; email_enviado: boolean }>("/api/usuarios/convites", novo);
      setLink({ token: r.token, tipo: "convite", nome: r.usuario.nome, enviadoPara: r.email_enviado ? r.usuario.email : null });
      setNovo({ nome: "", email: "", papel: "vendedor" });
    });
  };

  const gerarLink = (u: UsuarioResumo) =>
    acao(async () => {
      const r = await api.post<{ token: string; email_enviado: boolean }>(`/api/usuarios/${u.id}/link-senha`);
      setLink({ token: r.token, tipo: u.pendente ? "convite" : "redefinicao", nome: u.nome, enviadoPara: r.email_enviado ? u.email : null });
    });

  if (!lista) return erro ? <p className="erro bloco-erro">{erro}</p> : <p className="carregando">Carregando…</p>;
  const cheio = lista.limite !== null && lista.ativos >= lista.limite;

  return (
    <>
      <header className="topo">
        <div>
          <h1>Usuários</h1>
          <p className="sub">
            {lista.ativos} {lista.limite ? `de ${lista.limite}` : ""} usuários ativos · plano {PLANO_ROTULO[lista.plano]}
          </p>
        </div>
      </header>

      {erro && <p className="erro bloco-erro">{erro}</p>}
      {link && <LinkGerado {...link} aoFechar={() => setLink(null)} />}

      <section className="bloco">
        <h2>Convidar pessoa</h2>
        {cheio ? (
          <p className="aviso">O plano {PLANO_ROTULO[lista.plano]} permite até {lista.limite} usuários ativos. Desative alguém ou fale com o LajeCAD para mudar de plano.</p>
        ) : (
          <form className="form-convite" onSubmit={convidar}>
            <label>
              Nome
              <input id="conv-nome" value={novo.nome} onChange={(e) => setNovo({ ...novo, nome: e.target.value })} placeholder="Nome da pessoa" />
            </label>
            <label>
              E-mail *
              <input id="conv-email" type="email" required value={novo.email} onChange={(e) => setNovo({ ...novo, email: e.target.value })} placeholder="pessoa@fabrica.com.br" />
            </label>
            <label>
              Papel
              <select id="conv-papel" value={novo.papel} onChange={(e) => setNovo({ ...novo, papel: e.target.value as Papel })}>
                {PAPEIS.map((p) => <option key={p} value={p}>{PAPEL_ROTULO[p]} · {PAPEL_DESCRICAO[p]}</option>)}
              </select>
            </label>
            <button className="primario">Gerar convite</button>
          </form>
        )}
      </section>

      <section className="bloco">
        <div className="tabela-rolagem">
          <table className="tabela">
            <thead>
              <tr><th>Nome</th><th>E-mail</th><th>Papel</th><th>Situação</th><th>Último acesso</th><th /></tr>
            </thead>
            <tbody>
              {lista.usuarios.map((u) => {
                const eu = u.id === perfil?.usuario.id;
                return (
                  <tr key={u.id} className={u.ativo ? "" : "inativo"}>
                    <td>{u.nome}{eu && <span className="sub"> (você)</span>}</td>
                    <td>{u.email}</td>
                    <td>
                      <select
                        id={`papel-${u.id}`}
                        aria-label={`Papel de ${u.nome}`}
                        value={u.papel}
                        disabled={!u.ativo}
                        onChange={(e) => acao(() => api.patch(`/api/usuarios/${u.id}`, { papel: e.target.value }))}
                      >
                        {PAPEIS.map((p) => <option key={p} value={p}>{PAPEL_ROTULO[p]}</option>)}
                      </select>
                    </td>
                    <td>
                      <span className={`selo ${!u.ativo ? "perdido" : u.pendente ? "enviado" : "aprovado"}`}>
                        {!u.ativo ? "Desativado" : u.pendente ? "Convite pendente" : "Ativo"}
                      </span>
                    </td>
                    <td>{dataHora(u.ultimo_acesso)}</td>
                    <td className="acoes-linha">
                      {u.ativo && !eu && (
                        <button className="pequeno" onClick={() => gerarLink(u)}>
                          {u.pendente ? "Reenviar convite" : "Link de nova senha"}
                        </button>
                      )}
                      {!eu && (
                        u.ativo ? (
                          <BotaoConfirmar pequeno rotulo="Desativar" pergunta={`Desativar ${u.nome}? A pessoa sai na hora.`} confirmar="Sim, desativar"
                            aoConfirmar={() => acao(() => api.patch(`/api/usuarios/${u.id}`, { ativo: false }))} />
                        ) : (
                          <button className="pequeno" onClick={() => acao(() => api.patch(`/api/usuarios/${u.id}`, { ativo: true }))}>Reativar</button>
                        )
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
