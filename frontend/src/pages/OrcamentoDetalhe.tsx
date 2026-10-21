import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { PlantaSVG, type EstiloAmbiente } from "../components/PlantaSVG";
import { api } from "../lib/api";
import { brl, corSistema, data, num, numeroOrcamento, STATUS_ROTULO } from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { OrcamentoCompleto, Status } from "../lib/tipos";

const STATUS: Status[] = ["rascunho", "enviado", "aprovado", "perdido"];

/** Proposta comercial pronta para imprimir ou salvar em PDF pelo navegador. */
export function OrcamentoDetalhe() {
  const { id } = useParams();
  const navegar = useNavigate();
  const { pode } = useSessao();
  const [o, setO] = useState<OrcamentoCompleto | null>(null);
  const [erro, setErro] = useState("");

  useEffect(() => {
    api.get<OrcamentoCompleto>(`/api/orcamentos/${id}`).then(setO).catch((e) => setErro(e.message));
  }, [id]);

  if (erro) return <p className="erro bloco-erro">{erro}</p>;
  if (!o) return <p className="carregando">Carregando…</p>;

  const { dados } = o;
  const f = dados.config.fabrica;
  const c = dados.config.comercial;
  const numero = numeroOrcamento(o.numero);
  const editavel = pode("orcamentos.editar");
  const validade = new Date(new Date(o.criado_em).getTime() + c.validade_dias * 86400000).toISOString();

  const estilos: Record<string, EstiloAmbiente> = {};
  for (const p of dados.paginacao.paineis) estilos[p.id] = { cor: corSistema(p.sistema_id) };
  const grupos = dados.paginacao.paineis.map((p) => ({ cor: corSistema(p.sistema_id), lista: p.resultado.vigotas }));
  const nomeSistema = (sid: number) => dados.sistemas.find((s) => s.id === sid)?.nome ?? `Sistema ${sid}`;
  const sistemasUsados = [...new Set(dados.paginacao.paineis.map((p) => p.sistema_id))];

  async function mudarStatus(s: Status) {
    await api.patch(`/api/orcamentos/${o!.id}/status`, { status: s });
    setO({ ...o!, status: s });
  }

  async function excluir() {
    await api.del(`/api/orcamentos/${o!.id}`);
    navegar("/orcamentos");
  }

  return (
    <>
      <header className="topo nao-imprimir">
        <div>
          <p className="migalha"><Link to="/orcamentos">Orçamentos</Link> / {numero}{o.autor && ` · por ${o.autor}`}</p>
          <h1>{o.cliente}</h1>
        </div>
        <div className="acoes">
          {editavel ? (
            <div className="abas">
              {STATUS.map((s) => (
                <button key={s} className={o.status === s ? "ativo" : ""} onClick={() => mudarStatus(s)}>{STATUS_ROTULO[s]}</button>
              ))}
            </div>
          ) : (
            <span className={`selo ${o.status}`}>{STATUS_ROTULO[o.status]}</span>
          )}
          <button className="primario" onClick={() => window.print()}>Imprimir / PDF</button>
        </div>
      </header>

      <article className="proposta">
        <header className="proposta-cabecalho">
          <div>
            <h2>{f.nome}</h2>
            <p>CNPJ {f.cnpj} · {f.cidade}</p>
            <p>{f.telefone} · {f.email}</p>
          </div>
          <div className="proposta-num">
            <span>Proposta</span>
            <strong>Nº {numero.slice(1)}</strong>
            <span>Emitida em {data(o.criado_em)}</span>
            <span>Válida até {data(validade)}</span>
          </div>
        </header>

        <section className="proposta-cliente">
          <div><span>Cliente</span><strong>{o.cliente}</strong></div>
          <div><span>Obra</span><strong>{o.obra || "—"}</strong></div>
          <div><span>Cidade</span><strong>{o.cidade || "—"}</strong></div>
          <div><span>Contato</span><strong>{o.telefone || "—"}</strong></div>
        </section>

        <section className="proposta-planta">
          <h3>Paginação das lajes</h3>
          <PlantaSVG planta={dados.planta} estilos={estilos} vigotas={grupos} interativo={false} altura={380} />
          <ul className="legenda">
            {sistemasUsados.map((sid) => (
              <li key={sid}><span className="amb-cor" style={{ background: corSistema(sid) }} />{nomeSistema(sid)}</li>
            ))}
          </ul>
        </section>

        <section>
          <h3>Itens</h3>
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead>
                <tr><th>Descrição</th><th className="dir">Qtd.</th><th>Un.</th><th className="dir">Preço</th><th className="dir">Total</th></tr>
              </thead>
              <tbody>
                {dados.itens.map((i) => (
                  <tr key={i.descricao}>
                    <td>{i.descricao}</td>
                    <td className="dir mono">{num(i.quantidade)}</td>
                    <td>{i.unidade}</td>
                    <td className="dir mono">{brl(i.preco)}</td>
                    <td className="dir mono">{brl(i.total)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                {(dados.opcoes.margem_pct > 0 || dados.opcoes.desconto_pct > 0) && (
                  <tr><td colSpan={4}>Subtotal</td><td className="dir mono">{brl(dados.subtotal)}</td></tr>
                )}
                {dados.opcoes.desconto_pct > 0 && (
                  <tr><td colSpan={4}>Desconto</td><td className="dir mono">{num(dados.opcoes.desconto_pct, 1)}%</td></tr>
                )}
                <tr className="total">
                  <td colSpan={4}>Total · {num(o.area_m2)} m² · {brl(o.area_m2 ? o.total / o.area_m2 : 0)}/m²</td>
                  <td className="dir mono">{brl(o.total)}</td>
                </tr>
              </tfoot>
            </table>
          </div>
        </section>

        <section className="proposta-duas">
          <div>
            <h3>Vigotas para produção</h3>
            <div className="tabela-rolagem">
              <table className="tabela compacta">
                <thead><tr><th>Sistema</th><th className="dir">Comprimento</th><th className="dir">Qtd.</th></tr></thead>
                <tbody>
                  {dados.paginacao.producao.map((l) => (
                    <tr key={`${l.sistema_id}-${l.comprimento_m}`}>
                      <td>{nomeSistema(l.sistema_id)}</td>
                      <td className="dir mono">{num(l.comprimento_m)} m</td>
                      <td className="dir mono">{l.quantidade}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <div>
            <h3>Condições</h3>
            <p>{c.condicoes}</p>
            <h3>Observações</h3>
            <p>{c.observacoes}</p>
          </div>
        </section>
      </article>

      {editavel && (
        <p className="nao-imprimir excluir">
          <button className="perigo" onClick={excluir}>Excluir orçamento</button>
        </p>
      )}
    </>
  );
}
