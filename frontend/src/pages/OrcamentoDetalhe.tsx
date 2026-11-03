import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { CabecalhoDocumento } from "../components/CabecalhoDocumento";
import { PlantaSVG, type EstiloAmbiente } from "../components/PlantaSVG";
import { ProjetoDocumento } from "../components/ProjetoDocumento";
import { api } from "../lib/api";
import { brl, corSistema, data, num, numeroOrcamento, numeroProjeto, STATUS_PROJETO, STATUS_ROTULO } from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { Configuracao, OrcamentoCompleto, ProjetoCompleto, Status } from "../lib/tipos";
import { BotaoConfirmar } from "../components/BotaoConfirmar";
import { Historico } from "../components/Historico";

const STATUS: Status[] = ["rascunho", "enviado", "aprovado", "perdido"];

/** Proposta comercial e os projetos (ordens de fabricação) que saíram dela. */
export function OrcamentoDetalhe() {
  const { id } = useParams();
  const navegar = useNavigate();
  const { pode } = useSessao();
  const [o, setO] = useState<OrcamentoCompleto | null>(null);
  const [logoAtual, setLogoAtual] = useState<string | null>(null);
  const [comProjetos, setComProjetos] = useState(false);
  const [projetos, setProjetos] = useState<ProjetoCompleto[]>([]);
  const [erro, setErro] = useState("");

  const carregar = () => api.get<OrcamentoCompleto>(`/api/orcamentos/${id}`).then(setO).catch((e) => setErro(e.message));
  useEffect(() => {
    carregar();
    api.get<Configuracao>("/api/configuracao").then((c) => setLogoAtual(c.logo_url ?? null)).catch(() => {});
  }, [id]);

  // "Imprimir com os projetos": carrega cada projeto ativo para mostrar abaixo da proposta
  useEffect(() => {
    if (!comProjetos || !o) return;
    const ativos = o.situacao.projetos.filter((p) => p.status !== "cancelado");
    Promise.all(ativos.map((p) => api.get<ProjetoCompleto>(`/api/projetos/${p.id}`))).then(setProjetos)
      .catch((e) => setErro(e.message));
  }, [comProjetos, o]);

  if (erro) return <p className="erro bloco-erro">{erro}</p>;
  if (!o) return <p className="carregando">Carregando…</p>;

  const { dados, situacao } = o;
  const c = dados.config.comercial;
  const numero = numeroOrcamento(o.numero);
  const editavel = pode("orcamentos.editar");
  const podeEmitir = pode("projetos.emitir");
  const validade = new Date(new Date(o.criado_em).getTime() + c.validade_dias * 86400000).toISOString();
  const temProjetoAtivo = situacao.projetos.some((p) => p.status !== "cancelado");
  const rapido = dados.tipo === "rapido" || !dados.planta;

  const estilos: Record<string, EstiloAmbiente> = {};
  for (const p of dados.paginacao.paineis) estilos[p.id] = { cor: corSistema(p.sistema_id) };
  const grupos = dados.paginacao.paineis.map((p) => ({ cor: corSistema(p.sistema_id), lista: p.resultado.vigotas }));
  const nomeSistema = (sid: number) => dados.sistemas.find((s) => s.id === sid)?.nome ?? `Sistema ${sid}`;
  const sistemasUsados = [...new Set(dados.paginacao.paineis.map((p) => p.sistema_id))];

  async function mudarStatus(s: Status) {
    setErro("");
    try {
      await api.patch(`/api/orcamentos/${o!.id}/status`, { status: s });
      setO({ ...o!, status: s });
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  async function excluir() {
    try {
      await api.del(`/api/orcamentos/${o!.id}`);
      navegar("/orcamentos");
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  return (
    <>
      <header className="topo nao-imprimir">
        <div>
          <p className="migalha">
            <Link to="/orcamentos">Orçamentos</Link> / {numero} · {rapido ? "orçamento rápido" : "pela planta"}
            {o.autor && ` · por ${o.autor}`}
          </p>
          <h1>{o.cliente_id ? <Link to={`/clientes/${o.cliente_id}`} className="link-titulo">{o.cliente}</Link> : o.cliente}</h1>
        </div>
        <div className="acoes">
          {editavel && !temProjetoAtivo ? (
            <div className="abas">
              {STATUS.map((s) => (
                <button key={s} className={o.status === s ? "ativo" : ""} onClick={() => mudarStatus(s)}>{STATUS_ROTULO[s]}</button>
              ))}
            </div>
          ) : (
            <span className={`selo ${o.status}`}>{STATUS_ROTULO[o.status]}</span>
          )}
          {editavel && !temProjetoAtivo && <Link to={`/orcamentos/${o.id}/editar`} className="botao">Editar</Link>}
          {temProjetoAtivo && (
            <label className="check">
              <input id="imprimir-com-projetos" type="checkbox" checked={comProjetos} onChange={(e) => setComProjetos(e.target.checked)} />
              Incluir os projetos
            </label>
          )}
          <button className="primario" onClick={() => window.print()}>{comProjetos ? "Imprimir tudo" : "Imprimir orçamento"}</button>
        </div>
      </header>

      {erro && <p className="erro bloco-erro nao-imprimir">{erro}</p>}

      <section className="bloco situacao nao-imprimir">
        <div className="situacao-numeros">
          <div><span>Orçado</span><strong className="num">{num(o.area_m2)} m²</strong></div>
          <div><span>Já em projeto</span><strong className="num">{num(situacao.area_emitida_m2)} m²</strong></div>
          <div><span>Falta emitir</span><strong className="num">{num(situacao.saldo_m2)} m²</strong><small>{situacao.ambientes_restantes} ambiente{situacao.ambientes_restantes === 1 ? "" : "s"}</small></div>
        </div>
        <div className="situacao-projetos">
          {situacao.projetos.length === 0 ? (
            <p className="sub">Nenhum projeto emitido ainda.{o.status !== "aprovado" && " Aprove o orçamento para emitir o projeto."}</p>
          ) : (
            <ul>
              {situacao.projetos.map((p) => (
                <li key={p.id}>
                  <Link to={`/projetos/${p.id}`} className="num">{numeroProjeto(p.numero)}</Link>
                  <span>{p.ambientes} ambiente{p.ambientes === 1 ? "" : "s"} · {num(p.area_m2)} m²</span>
                  <span className={`selo projeto-${p.status}`}>{STATUS_PROJETO[p.status]}</span>
                </li>
              ))}
            </ul>
          )}
          {podeEmitir && o.status === "aprovado" && situacao.ambientes_restantes > 0 && (
            <Link to={`/orcamentos/${o.id}/emitir`} className="botao primario">
              {situacao.projetos.length ? "Emitir o restante" : "Emitir projeto"}
            </Link>
          )}
        </div>
      </section>

      <article className="proposta">
        <CabecalhoDocumento
          fabrica={dados.config.fabrica}
          logoUrl={logoAtual ?? dados.config.logo_url}
          titulo="Proposta"
          numero={`Nº ${numero.slice(1)}`}
          linhas={[`Emitida em ${data(o.criado_em)}`, `Válida até ${data(validade)}`]}
        />

        <section className="proposta-cliente">
          <div><span>Cliente</span><strong>{o.cliente}</strong></div>
          <div><span>Obra</span><strong>{o.obra || "—"}</strong></div>
          <div><span>Cidade</span><strong>{o.cidade || "—"}</strong></div>
          <div><span>Contato</span><strong>{o.telefone || "—"}</strong></div>
        </section>

        {rapido ? (
          <section>
            <h3>Lajes orçadas</h3>
            <div className="tabela-rolagem">
              <table className="tabela compacta">
                <thead>
                  <tr><th>Cômodo</th><th>Sistema</th><th className="dir">Vão × largura</th><th className="dir">Área</th><th className="dir">Vigotas</th></tr>
                </thead>
                <tbody>
                  {dados.paginacao.paineis.map((p) => {
                    const cm = dados.comodos?.find((x) => x.id === p.id);
                    const comps = [...new Set(p.resultado.vigotas.map((v) => v.comprimento_m))];
                    return (
                      <tr key={p.id}>
                        <td>{p.nome}</td>
                        <td>{nomeSistema(p.sistema_id)}</td>
                        <td className="dir num">{cm ? `${num(cm.vao_m)} × ${num(cm.largura_m)} m` : "—"}</td>
                        <td className="dir num">{num(p.resultado.area_m2)} m²</td>
                        <td className="dir num">{p.resultado.quantitativos.vigotas_un} × {comps.map((x) => num(x)).join("/")} m</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>
        ) : (
          <section className="proposta-planta">
            <h3>Paginação das lajes</h3>
            <PlantaSVG planta={dados.planta!} estilos={estilos} vigotas={grupos} interativo={false} altura={380} />
            <ul className="legenda">
              {sistemasUsados.map((sid) => (
                <li key={sid}><span className="amb-cor" style={{ background: corSistema(sid) }} />{nomeSistema(sid)}</li>
              ))}
            </ul>
          </section>
        )}

        <section>
          <h3>Itens</h3>
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead>
                <tr><th>Descrição</th><th className="dir">Qtd.</th><th>Un.</th><th className="dir">Preço</th><th className="dir">Total</th></tr>
              </thead>
              <tbody>
                {dados.itens.map((i, n) => (
                  <tr key={n}>
                    <td>{i.descricao}</td>
                    <td className="dir num">{num(i.quantidade)}</td>
                    <td>{i.unidade}</td>
                    <td className="dir num">{brl(i.preco)}</td>
                    <td className="dir num">{brl(i.total)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                {(dados.opcoes.margem_pct > 0 || dados.opcoes.desconto_pct > 0) && (
                  <tr><td colSpan={4}>Subtotal</td><td className="dir num">{brl(dados.subtotal)}</td></tr>
                )}
                {dados.opcoes.desconto_pct > 0 && (
                  <tr><td colSpan={4}>Desconto</td><td className="dir num">{num(dados.opcoes.desconto_pct, 1)}%</td></tr>
                )}
                <tr className="total">
                  <td colSpan={4}>Total · {num(o.area_m2)} m² · {brl(o.area_m2 ? o.total / o.area_m2 : 0)}/m²</td>
                  <td className="dir num">{brl(o.total)}</td>
                </tr>
              </tfoot>
            </table>
          </div>
        </section>

        <section className="proposta-duas">
          <div>
            <h3>Condições</h3>
            <p>{c.condicoes}</p>
          </div>
          <div>
            <h3>Observações</h3>
            <p>{c.observacoes}</p>
          </div>
        </section>
      </article>

      {comProjetos && projetos.map((p) => (
        <div key={p.id} className="quebra-pagina">
          <ProjetoDocumento projeto={p} />
        </div>
      ))}

      <Historico key={`${o.status}-${o.atualizado_em}-${situacao.projetos.map((p) => p.status).join()}`} entidade="orcamento" id={o.id} />

      {editavel && !temProjetoAtivo && (
        <p className="nao-imprimir excluir">
          <BotaoConfirmar rotulo="Excluir orçamento" pergunta="Excluir este orçamento? Não dá para desfazer." confirmar="Sim, excluir" aoConfirmar={excluir} />
        </p>
      )}
    </>
  );
}
