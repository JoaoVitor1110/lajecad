import { NavLink } from "react-router-dom";

/** Troca entre os dois jeitos de começar um orçamento (antes eram dois itens no menu). */
export function TipoOrcamento() {
  const classe = ({ isActive }: { isActive: boolean }) => (isActive ? "ativo" : "");
  return (
    <nav className="abas" aria-label="Tipo de orçamento">
      <NavLink to="/orcamentos/rapido" className={classe}>Pelas medidas</NavLink>
      <NavLink to="/orcamentos/novo" className={classe}>Pela planta (DWG/DXF)</NavLink>
    </nav>
  );
}
