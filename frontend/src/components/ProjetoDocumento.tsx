import { CabecalhoDocumento } from "./CabecalhoDocumento";
import { PlantaSVG, type EstiloAmbiente } from "./PlantaSVG";
import { corSistema, data, num, numeroOrcamento, numeroProjeto, STATUS_PROJETO } from "../lib/formato";
import type { ProjetoCompleto } from "../lib/tipos";

/** Projeto da laje para a produção: é a ordem de fabricação impressa. */
export function ProjetoDocumento({ projeto }: { projeto: ProjetoCompleto }) {
  const d = projeto.dados;
  const nomeSistema = (id: number) => d.sistemas.find((s) => s.id === id)?.nome ?? `Sistema ${id}`;
  const sistemasUsados = [...new Set(d.paineis.map((p) => p.sistema_id))];
  const linhas = [`Orçamento ${numeroOrcamento(d.orcamento.numero)}`, `Emitido em ${data(projeto.criado_em)}`];
  if (projeto.status !== "emitido") linhas.push(STATUS_PROJETO[projeto.status]);

  const estilos: Record<string, EstiloAmbiente> = {};
  for (const p of d.paineis) estilos[p.id] = { cor: corSistema(p.sistema_id), selecionado: true };
  const comodo = (id: string) => d.comodos.find((c) => c.id === id);

  return (
    <article className="proposta documento-projeto">
      <CabecalhoDocumento
        fabrica={d.config.fabrica}
        logoUrl={d.config.logo_url}
        titulo="Projeto · Ordem de fabricação"
        numero={numeroProjeto(projeto.numero)}
        linhas={linhas}
      />

      <section className="proposta-cliente">
        <div><span>Cliente</span><strong>{d.orcamento.cliente}</strong></div>
        <div><span>Obra</span><strong>{d.orcamento.obra || "—"}</strong></div>
        <div><span>Cidade</span><strong>{d.orcamento.cidade || "—"}</strong></div>
        <div><span>Área deste projeto</span><strong>{num(projeto.area_m2)} m²</strong></div>
      </section>

      {d.planta && (
        <section className="proposta-planta">
          <h3>Paginação</h3>
          <PlantaSVG
            planta={d.planta}
            estilos={estilos}
            vigotas={d.paineis.map((p) => ({ cor: corSistema(p.sistema_id), lista: p.resultado.vigotas }))}
            interativo={false}
            altura={380}
          />
          <ul className="legenda">
            {sistemasUsados.map((sid) => (
              <li key={sid}><span className="amb-cor" style={{ background: corSistema(sid) }} />{nomeSistema(sid)}</li>
            ))}
            {d.planta.ambientes.length > d.paineis.length && <li className="sub">Ambientes sem cor ficam para outro projeto</li>}
          </ul>
        </section>
      )}

      <section>
        <h3>Ambientes</h3>
        <div className="tabela-rolagem">
          <table className="tabela compacta">
            <thead>
              <tr><th>Ambiente</th><th>Sistema</th><th className="dir">Dimensões</th><th className="dir">Área</th><th className="dir">Maior vão</th><th className="dir">Vigotas</th></tr>
            </thead>
            <tbody>
              {d.paineis.map((p) => {
                const c = comodo(p.id);
                return (
                  <tr key={p.id}>
                    <td>{p.nome}</td>
                    <td>{nomeSistema(p.sistema_id)}</td>
                    <td className="dir mono">{c ? `${num(c.vao_m)} × ${num(c.largura_m)} m` : "na planta"}</td>
                    <td className="dir mono">{num(p.resultado.area_m2)} m²</td>
                    <td className="dir mono">{num(p.resultado.vao_maximo_m)} m</td>
                    <td className="dir mono">{p.resultado.quantitativos.vigotas_un}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="proposta-duas">
        <div>
          <h3>Vigotas a fabricar</h3>
          <div className="tabela-rolagem">
            <table className="tabela compacta tabela-producao">
              <thead><tr><th>Sistema</th><th className="dir">Comprimento</th><th className="dir">Qtd.</th><th className="centro">Feito</th></tr></thead>
              <tbody>
                {d.producao.map((l) => (
                  <tr key={`${l.sistema_id}-${l.comprimento_m}`}>
                    <td>{nomeSistema(l.sistema_id)}</td>
                    <td className="dir mono">{num(l.comprimento_m)} m</td>
                    <td className="dir mono">{l.quantidade}</td>
                    <td className="centro"><span className="caixa-marcar" aria-hidden="true" /></td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr><td colSpan={2}>Total</td><td className="dir mono">{d.quantitativos.vigotas_un}</td><td className="dir mono">{num(d.quantitativos.vigotas_ml)} m</td></tr>
              </tfoot>
            </table>
          </div>
        </div>
        <div>
          <h3>Materiais da obra</h3>
          <dl className="materiais">
            <div><dt>Blocos de enchimento</dt><dd className="mono">{d.quantitativos.blocos_un} un</dd></div>
            <div><dt>Tela soldada (painel 2,0 × 3,0 m)</dt><dd className="mono">{d.quantitativos.tela_paineis} pç</dd></div>
            <div><dt>Escoras</dt><dd className="mono">{d.quantitativos.escoras_un} un</dd></div>
            <div><dt>Concreto da capa</dt><dd className="mono">{num(d.quantitativos.concreto_m3)} m³</dd></div>
          </dl>
          {(d.avisos.length > 0 || projeto.observacoes) && <h3>Observações</h3>}
          {d.avisos.map((a) => <p key={a} className="aviso aviso-doc">{a}</p>)}
          {projeto.observacoes && <p>{projeto.observacoes}</p>}
        </div>
      </section>

      <footer className="assinaturas">
        <div><span />Responsável técnico</div>
        <div><span />Produção</div>
        <div><span />Conferência</div>
      </footer>
    </article>
  );
}
