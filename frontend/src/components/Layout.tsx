import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { salvarToken } from "../lib/api";
import { APP_NOME } from "../config";

const LINKS = [
  { para: "/", rotulo: "Painel", fim: true },
  { para: "/orcamentos", rotulo: "Orçamentos", fim: true },
  { para: "/orcamentos/novo", rotulo: "Novo orçamento", fim: true },
  { para: "/sistemas", rotulo: "Sistemas & preços", fim: false },
  { para: "/configuracoes", rotulo: "Configurações", fim: false },
];

export function Layout() {
  const navegar = useNavigate();
  return (
    <div className="app">
      <aside className="lateral">
        <div className="marca">
          <span className="marca-icone" aria-hidden="true">
            <i /><i /><i /><i />
          </span>
          {APP_NOME}
        </div>
        <nav>
          {LINKS.map((l) => (
            <NavLink key={l.para} to={l.para} end={l.fim} className={({ isActive }) => (isActive ? "ativo" : "")}>
              {l.rotulo}
            </NavLink>
          ))}
        </nav>
        <button
          className="sair"
          onClick={() => {
            salvarToken(null);
            navegar("/login");
          }}
        >
          Sair
        </button>
      </aside>
      <main className="conteudo">
        <Outlet />
      </main>
    </div>
  );
}
