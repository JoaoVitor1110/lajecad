import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { PAPEL_ROTULO } from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { Perfil } from "../lib/tipos";
import { APP_NOME } from "../config";

interface Link {
  para: string;
  rotulo: string;
  fim?: boolean;
  permissao?: string;
}

const LINKS_FABRICA: Link[] = [
  { para: "/", rotulo: "Painel", fim: true },
  { para: "/orcamentos", rotulo: "Orçamentos", fim: true },
  { para: "/orcamentos/rapido", rotulo: "Orçamento rápido", fim: true, permissao: "orcamentos.editar" },
  { para: "/orcamentos/novo", rotulo: "Orçamento pela planta", fim: true, permissao: "orcamentos.editar" },
  { para: "/projetos", rotulo: "Projetos (OF)" },
  { para: "/logistica", rotulo: "Logística" },
  { para: "/sistemas", rotulo: "Sistemas & preços" },
  { para: "/configuracoes", rotulo: "Configurações" },
  { para: "/usuarios", rotulo: "Usuários", permissao: "usuarios.gerenciar" },
];

export function Layout() {
  const navegar = useNavigate();
  const { perfil, sair, entrar, pode } = useSessao();
  if (!perfil) return null;
  const { usuario, empresa } = perfil;

  const links = empresa ? LINKS_FABRICA.filter((l) => !l.permissao || pode(l.permissao)) : [];

  async function voltarAoAdmin() {
    await entrar(await api.post<{ token: string } & Perfil>("/api/admin/sair-da-empresa"));
    navegar("/admin");
  }

  return (
    <div className="app">
      <aside className="lateral">
        <div className="marca">
          <span className="marca-icone" aria-hidden="true">
            <i /><i /><i /><i />
          </span>
          {APP_NOME}
        </div>
        {empresa && <p className="lateral-empresa" title={empresa.nome}>{empresa.nome}</p>}
        <nav>
          {links.map((l) => (
            <NavLink key={l.para} to={l.para} end={l.fim} className={({ isActive }) => (isActive ? "ativo" : "")}>
              {l.rotulo}
            </NavLink>
          ))}
          {usuario.superadmin && (
            <NavLink to="/admin" className={({ isActive }) => `admin-link${isActive ? " ativo" : ""}`}>
              Empresas (admin)
            </NavLink>
          )}
        </nav>
        <div className="lateral-usuario">
          <NavLink to="/conta" className={({ isActive }) => `conta-link${isActive ? " ativo" : ""}`}>
            <strong>{usuario.nome}</strong>
            <span>{usuario.superadmin && empresa ? "Suporte LajeCAD" : PAPEL_ROTULO[usuario.papel]}</span>
          </NavLink>
          <button
            className="sair"
            onClick={() => {
              sair();
              navegar("/login");
            }}
          >
            Sair
          </button>
        </div>
      </aside>
      <main className="conteudo">
        {usuario.superadmin && empresa && (
          <div className="faixa-suporte" role="status">
            <span>Você está acessando <strong>{empresa.nome}</strong> como suporte, com permissões de dono.</span>
            <button onClick={voltarAoAdmin}>Voltar para Empresas</button>
          </div>
        )}
        <Outlet />
      </main>
    </div>
  );
}
