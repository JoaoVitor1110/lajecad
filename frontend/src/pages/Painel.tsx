import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { brl, data, num, numeroOrcamento, STATUS_ROTULO } from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { OrcamentoResumo } from "../lib/tipos";

export function Painel() {
  const { perfil, pode } = useSessao();
  const [lista, setLista] = useState<OrcamentoResumo[] | null>(null);

  useEffect(() => {
    api.get<OrcamentoResumo[]>("/api/orcamentos").then(setLista).catch(() => setLista([]));
  }, []);

  if (!lista) return <p className="carregando">Carregando…</p>;

  const aprovados = lista.filter((o) => o.status === "aprovado");
  const decididos = lista.filter((o) => o.status === "aprovado" || o.status === "perdido");
  const conversao = decididos.length ? (aprovados.length / decididos.length) * 100 : 0;
  const m2 = lista.reduce((s, o) => s + o.area_m2, 0);

  return (
    <>
      <header className="topo">
        <div>
          <h1>Painel</h1>
          <p className="sub">Olá, {perfil?.usuario.nome.split(" ")[0]}. Resumo dos orçamentos da {perfil?.empresa?.nome}.</p>
        </div>
        {pode("orcamentos.editar") && <Link to="/orcamentos/novo" className="botao primario">Novo orçamento</Link>}
      </header>

      <section className="indicadores">
        <div className="indicador">
          <span>Orçamentos</span>
          <strong>{lista.length}</strong>
        </div>
        <div className="indicador">
          <span>Área orçada</span>
          <strong>{num(m2, 0)} m²</strong>
        </div>
        <div className="indicador">
          <span>Vendido (aprovados)</span>
          <strong>{brl(aprovados.reduce((s, o) => s + o.total, 0))}</strong>
        </div>
        <div className="indicador">
          <span>Conversão</span>
          <strong>{decididos.length ? `${num(conversao, 0)}%` : "—"}</strong>
        </div>
      </section>

      <section className="bloco">
        <h2>Últimos orçamentos</h2>
        {lista.length === 0 ? (
          <div className="vazio">
            <p>Nenhum orçamento ainda.</p>
            <p>Comece enviando o DXF de um projeto, ou use a planta de exemplo para ver o fluxo completo.</p>
            {pode("orcamentos.editar") && <Link to="/orcamentos/novo" className="botao primario">Criar o primeiro orçamento</Link>}
          </div>
        ) : (
          <TabelaOrcamentos lista={lista.slice(0, 8)} />
        )}
      </section>
    </>
  );
}

export function TabelaOrcamentos({ lista }: { lista: OrcamentoResumo[] }) {
  return (
    <div className="tabela-rolagem">
      <table className="tabela">
        <thead>
          <tr>
            <th>Nº</th>
            <th>Cliente</th>
            <th>Obra</th>
            <th>Data</th>
            <th>Por</th>
            <th className="dir">Área</th>
            <th className="dir">Total</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {lista.map((o) => (
            <tr key={o.id}>
              <td className="mono"><Link to={`/orcamentos/${o.id}`}>{numeroOrcamento(o.numero)}</Link></td>
              <td><Link to={`/orcamentos/${o.id}`}>{o.cliente}</Link></td>
              <td>{o.obra || "—"}</td>
              <td>{data(o.criado_em)}</td>
              <td>{o.autor ?? "—"}</td>
              <td className="dir mono">{num(o.area_m2)} m²</td>
              <td className="dir mono">{brl(o.total)}</td>
              <td><span className={`selo ${o.status}`}>{STATUS_ROTULO[o.status]}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
