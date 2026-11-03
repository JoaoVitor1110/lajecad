import { useEffect, useState } from "react";
import { Link as RouterLink, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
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

// o dia a dia em cima; os cadastros, que mudam pouco, num grupo separado embaixo
const LINKS_FABRICA: Link[] = [
  { para: "/", rotulo: "Painel", fim: true },
  { para: "/orcamentos", rotulo: "Orçamentos" },
  { para: "/clientes", rotulo: "Clientes" },
  { para: "/projetos", rotulo: "Projetos (OF)" },
  { para: "/logistica", rotulo: "Logística" },
];
const LINKS_CADASTROS: Link[] = [
  { para: "/sistemas", rotulo: "Sistemas & preços" },
  { para: "/configuracoes", rotulo: "Configurações" },
  { para: "/usuarios", rotulo: "Usuários", permissao: "usuarios.gerenciar" },
  { para: "/atividade", rotulo: "Atividade", permissao: "config.editar" },
  { para: "/assinatura", rotulo: "Assinatura", permissao: "assinatura.gerenciar" },
];

export function Layout() {
  const navegar = useNavigate();
  const { pathname } = useLocation();
  const { perfil, sair, entrar, pode } = useSessao();
  // menu hambúrguer do celular: fecha ao trocar de página e com Esc
  const [menuAberto, setMenuAberto] = useState(false);
  useEffect(() => setMenuAberto(false), [pathname]);
  useEffect(() => {
    if (!menuAberto) return;
    const fechar = (e: KeyboardEvent) => e.key === "Escape" && setMenuAberto(false);
    document.addEventListener("keydown", fechar);
    document.body.classList.add("menu-aberto");
    return () => {
      document.removeEventListener("keydown", fechar);
      document.body.classList.remove("menu-aberto");
    };
  }, [menuAberto]);
  if (!perfil) return null;
  const { usuario, empresa } = perfil;

  const permitidos = (lista: Link[]) => (empresa ? lista.filter((l) => !l.permissao || pode(l.permissao)) : []);
  const links = permitidos(LINKS_FABRICA);
  const cadastros = permitidos(LINKS_CADASTROS);
  const item = (l: Link) => (
    <NavLink key={l.para} to={l.para} end={l.fim} className={({ isActive }) => (isActive ? "ativo" : "")}>
      {l.rotulo}
    </NavLink>
  );

  async function voltarAoAdmin() {
    await entrar(await api.post<{ token: string } & Perfil>("/api/admin/sair-da-empresa"));
    navegar("/admin");
  }

  return (
    <div className="app">
      <aside className={`lateral${menuAberto ? " aberto" : ""}`}>
        <div className="lateral-topo">
          <div className="marca">
            <span className="marca-icone" aria-hidden="true">
              <i /><i /><i /><i />
            </span>
            {APP_NOME}
          </div>
          {empresa && <p className="lateral-empresa" title={empresa.nome}>{empresa.nome}</p>}
          <button
            className="menu-botao"
            aria-expanded={menuAberto}
            aria-controls="menu-principal"
            aria-label={menuAberto ? "Fechar menu" : "Abrir menu"}
            onClick={() => setMenuAberto(!menuAberto)}
          >
            <span /><span /><span />
          </button>
        </div>
        <div className="lateral-menu" id="menu-principal">
          {empresa && pode("orcamentos.editar") && (
            <RouterLink to="/orcamentos/rapido" className="botao primario novo-orcamento">Novo orçamento</RouterLink>
          )}
          <nav>
            {links.map(item)}
            {cadastros.length > 0 && <span className="nav-grupo">Cadastros</span>}
            {cadastros.map(item)}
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
        </div>
      </aside>
      {menuAberto && <div className="menu-fundo" aria-hidden="true" onClick={() => setMenuAberto(false)} />}
      <main className="conteudo">
        {usuario.superadmin && empresa && (
          <div className="faixa-suporte" role="status">
            <span>Você está acessando <strong>{empresa.nome}</strong> como suporte, com permissões de dono.</span>
            <button onClick={voltarAoAdmin}>Voltar para Empresas</button>
          </div>
        )}
        {empresa?.assinatura.aviso && pathname !== "/assinatura" && (
          <div className={`faixa-assinatura${empresa.assinatura.liberada ? "" : " bloqueada"}`} role="status">
            <span>
              {!empresa.assinatura.liberada && <strong>Modo só leitura. </strong>}
              {empresa.assinatura.aviso}
              {!pode("assinatura.gerenciar") && " Fale com o dono da fábrica."}
            </span>
            {pode("assinatura.gerenciar") && <RouterLink to="/assinatura" className="botao">Ver assinatura</RouterLink>}
          </div>
        )}
        <Outlet />
      </main>
    </div>
  );
}
