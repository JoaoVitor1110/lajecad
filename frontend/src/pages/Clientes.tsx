import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../lib/api";
import {
  brl, data, dataCurta, num, numeroEntrega, numeroOrcamento, numeroProjeto, peso, STATUS_ENTREGA, STATUS_PROJETO, STATUS_ROTULO,
} from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { Cliente, ClienteCompleto, ClienteResumo } from "../lib/tipos";
import { Historico } from "../components/Historico";

/** Clientes da fábrica, com busca por nome, cidade ou telefone. */
export function Clientes() {
  const [busca, setBusca] = useState("");
  const [lista, setLista] = useState<ClienteResumo[] | null>(null);
  const [erro, setErro] = useState("");
  const pedido = useRef(0);

  useEffect(() => {
    const meu = ++pedido.current; // só a busca mais recente pode mudar a lista
    const t = setTimeout(() => {
      api.get<ClienteResumo[]>(`/api/clientes?q=${encodeURIComponent(busca.trim())}`)
        .then((r) => meu === pedido.current && (setLista(r), setErro("")))
        .catch((e) => meu === pedido.current && setErro(e.message));
    }, 200);
    return () => clearTimeout(t);
  }, [busca]);

  return (
    <>
      <header className="topo">
        <div>
          <h1>Clientes</h1>
          <p className="sub">Criados sozinhos a partir dos orçamentos · {lista ? `${lista.length} cliente${lista.length === 1 ? "" : "s"}` : "…"}</p>
        </div>
      </header>
      <div className="filtros">
        <input id="busca-clientes" type="search" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Buscar por nome, cidade ou telefone" />
      </div>
      {erro && <p className="erro bloco-erro">{erro}</p>}
      <section className="bloco">
        {!lista ? (
          erro ? null : <p className="carregando">Carregando…</p>
        ) : lista.length === 0 ? (
          <p className="vazio">{busca ? "Nenhum cliente encontrado." : "Os clientes aparecem aqui quando você salva o primeiro orçamento."}</p>
        ) : (
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead>
                <tr><th>Cliente</th><th className="so-largo">Telefone</th><th className="so-largo">Cidade</th><th className="dir">Orçamentos</th><th className="dir">Vendido</th><th className="so-largo">Último orçamento</th></tr>
              </thead>
              <tbody>
                {lista.map((c) => (
                  <tr key={c.id}>
                    <td><Link to={`/clientes/${c.id}`}>{c.nome}</Link></td>
                    <td className="so-largo">{c.telefone || "—"}</td>
                    <td className="so-largo">{c.cidade || "—"}</td>
                    <td className="dir num">{c.orcamentos}</td>
                    <td className="dir num">{c.vendido ? brl(c.vendido) : "—"}</td>
                    <td className="so-largo">{c.ultimo_orcamento ? data(c.ultimo_orcamento) : "—"}</td>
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

/** Ficha do cliente: dados (editáveis) e o histórico de orçamentos, projetos e entregas. */
export function ClienteDetalhe() {
  const { id } = useParams();
  const { pode } = useSessao();
  const [c, setC] = useState<ClienteCompleto | null>(null);
  const [form, setForm] = useState<Omit<Cliente, "id" | "criado_em"> | null>(null);
  const [msg, setMsg] = useState({ ok: "", erro: "" });

  const carregar = () =>
    api.get<ClienteCompleto>(`/api/clientes/${id}`).then((r) => {
      setC(r);
      setForm({ nome: r.nome, telefone: r.telefone, email: r.email, cidade: r.cidade, observacoes: r.observacoes });
    }).catch((e) => setMsg({ ok: "", erro: e.message }));
  useEffect(() => {
    carregar();
  }, [id]);

  if (!c || !form) return msg.erro ? <p className="erro bloco-erro">{msg.erro}</p> : <p className="carregando">Carregando…</p>;
  const editavel = pode("orcamentos.editar");

  async function salvar(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api.put(`/api/clientes/${c!.id}`, form);
      setMsg({ ok: "Cliente salvo.", erro: "" });
      carregar();
    } catch (x) {
      setMsg({ ok: "", erro: (x as Error).message });
    }
  }

  return (
    <>
      <header className="topo">
        <div>
          <p className="migalha"><Link to="/clientes">Clientes</Link> / {c.nome}</p>
          <h1>{c.nome}</h1>
          <p className="sub">{[c.telefone, c.cidade].filter(Boolean).join(" · ") || "Sem telefone e cidade"}</p>
        </div>
        {editavel && <Link to="/orcamentos/rapido" state={{ cliente: c }} className="botao primario">Novo orçamento para este cliente</Link>}
      </header>

      <section className="bloco painel-kpis kpis-cliente">
        <div className="indicador"><span>Orçamentos</span><strong>{c.resumo.orcamentos}</strong><small>{c.resumo.aprovados} aprovado{c.resumo.aprovados === 1 ? "" : "s"}</small></div>
        <div className="indicador"><span>Vendido</span><strong>{brl(c.resumo.vendido)}</strong></div>
        <div className="indicador"><span>Área vendida</span><strong>{num(c.resumo.area_vendida_m2, 0)} m²</strong></div>
        <div className="indicador"><span>Cliente desde</span><strong>{data(c.criado_em)}</strong></div>
      </section>

      <div className="painel-linha largo-estreito">
        <section className="bloco">
          <h2>Orçamentos</h2>
          {c.orcamentos.length === 0 ? <p className="vazio-mini">Nenhum orçamento.</p> : (
            <div className="tabela-rolagem">
              <table className="tabela compacta">
                <thead><tr><th>Nº</th><th>Obra</th><th>Data</th><th className="dir">Área</th><th className="dir">Total</th><th>Situação</th></tr></thead>
                <tbody>
                  {c.orcamentos.map((o) => (
                    <tr key={o.id}>
                      <td className="num"><Link to={`/orcamentos/${o.id}`}>{numeroOrcamento(o.numero)}</Link></td>
                      <td>{o.obra || "—"}</td>
                      <td>{data(o.criado_em)}</td>
                      <td className="dir num">{num(o.area_m2)} m²</td>
                      <td className="dir num">{brl(o.total)}</td>
                      <td><span className={`selo ${o.status}`}>{STATUS_ROTULO[o.status]}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {(c.projetos.length > 0 || c.entregas.length > 0) && (
            <div className="grade-2 historico-cliente">
              <div>
                <h3>Projetos (OF)</h3>
                {c.projetos.length === 0 ? <p className="vazio-mini">Nenhum.</p> : (
                  <ul className="lista-painel">
                    {c.projetos.map((p) => (
                      <li key={p.id}>
                        <Link to={`/projetos/${p.id}`} className="num">{numeroProjeto(p.numero)}</Link>
                        <span className="sub">{num(p.area_m2)} m²</span>
                        <span className={`selo projeto-${p.status}`}>{STATUS_PROJETO[p.status]}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div>
                <h3>Entregas</h3>
                {c.entregas.length === 0 ? <p className="vazio-mini">Nenhuma.</p> : (
                  <ul className="lista-painel">
                    {c.entregas.map((e) => (
                      <li key={e.id}>
                        <Link to={`/logistica/${e.id}`} className="num">{numeroEntrega(e.numero)}</Link>
                        <span className="sub">{dataCurta(e.data)} · {peso(e.peso_kg)}</span>
                        <span className={`selo entrega-${e.status}`}>{STATUS_ENTREGA[e.status]}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          )}
        </section>

        <section className="bloco">
          <h2>Dados do cliente</h2>
          <form className="estreito" onSubmit={salvar}>
            <label>Nome<input id="cli-f-nome" required readOnly={!editavel} value={form.nome} onChange={(e) => setForm({ ...form, nome: e.target.value })} /></label>
            <label>Telefone / WhatsApp<input id="cli-f-tel" readOnly={!editavel} value={form.telefone} onChange={(e) => setForm({ ...form, telefone: e.target.value })} /></label>
            <label>E-mail<input id="cli-f-email" type="email" readOnly={!editavel} value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></label>
            <label>Cidade<input id="cli-f-cidade" readOnly={!editavel} value={form.cidade} onChange={(e) => setForm({ ...form, cidade: e.target.value })} /></label>
            <label>Observações<textarea id="cli-f-obs" rows={3} readOnly={!editavel} value={form.observacoes} onChange={(e) => setForm({ ...form, observacoes: e.target.value })} /></label>
            {msg.erro && <p className="erro">{msg.erro}</p>}
            {msg.ok && <p className="sucesso">{msg.ok}</p>}
            {editavel && <button className="primario">Salvar cliente</button>}
          </form>
        </section>
      </div>
      <Historico key={c.nome + c.telefone + c.email + c.cidade + c.observacoes} entidade="cliente" id={c.id} />
    </>
  );
}
