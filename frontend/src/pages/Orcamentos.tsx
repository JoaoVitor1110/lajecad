import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { brl, data, num, numeroOrcamento, STATUS_ROTULO } from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { OrcamentoResumo, Status } from "../lib/tipos";

const FILTROS: (Status | "todos")[] = ["todos", "rascunho", "enviado", "aprovado", "perdido"];

export function Orcamentos() {
  const { pode } = useSessao();
  const [lista, setLista] = useState<OrcamentoResumo[] | null>(null);
  const [filtro, setFiltro] = useState<Status | "todos">("todos");
  const [busca, setBusca] = useState("");
  const [erro, setErro] = useState("");

  useEffect(() => {
    api.get<OrcamentoResumo[]>("/api/orcamentos").then(setLista).catch((e) => setErro(e.message));
  }, []);

  const termo = busca.trim().toLowerCase();
  const visiveis = (lista ?? []).filter(
    (o) =>
      (filtro === "todos" || o.status === filtro) &&
      (!termo || `${o.numero} ${o.cliente} ${o.obra} ${o.cidade} ${o.autor ?? ""}`.toLowerCase().includes(termo)),
  );

  return (
    <>
      <header className="topo">
        <div>
          <h1>Orçamentos</h1>
          <p className="sub">{lista ? `${lista.length} no total` : erro ? "Não foi possível carregar" : "Carregando…"}</p>
        </div>
        {pode("orcamentos.editar") && <Link to="/orcamentos/rapido" className="botao primario">Novo orçamento</Link>}
      </header>
      {erro && <p className="erro bloco-erro">{erro}</p>}
      <div className="filtros">
        <div className="abas">
          {FILTROS.map((f) => (
            <button key={f} className={filtro === f ? "ativo" : ""} onClick={() => setFiltro(f)}>
              {f === "todos" ? "Todos" : STATUS_ROTULO[f]}
            </button>
          ))}
        </div>
        <input
          id="busca-orcamentos"
          type="search"
          placeholder="Buscar cliente, obra ou cidade"
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
        />
      </div>
      <section className="bloco">
        {visiveis.length ? <TabelaOrcamentos lista={visiveis} /> : <p className="vazio">Nenhum orçamento encontrado.</p>}
      </section>
    </>
  );
}

function TabelaOrcamentos({ lista }: { lista: OrcamentoResumo[] }) {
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
              <td className="num"><Link to={`/orcamentos/${o.id}`}>{numeroOrcamento(o.numero)}</Link></td>
              <td><Link to={`/orcamentos/${o.id}`}>{o.cliente}</Link></td>
              <td>{o.obra || "—"}</td>
              <td>{data(o.criado_em)}</td>
              <td>{o.autor ?? "—"}</td>
              <td className="dir num">{num(o.area_m2)} m²</td>
              <td className="dir num">{brl(o.total)}</td>
              <td><span className={`selo ${o.status}`}>{STATUS_ROTULO[o.status]}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
