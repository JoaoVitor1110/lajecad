import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { GraficoColunas } from "../components/GraficoColunas";
import { api } from "../lib/api";
import {
  brl, brlCompacto, data, diaAgenda, num, numeroEntrega, numeroOrcamento, pct, PERIODO_ROTULO, peso, PLANO_ROTULO, STATUS_ENTREGA,
  STATUS_ROTULO,
} from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { DadosPainel } from "../lib/tipos";

const PERIODOS = [
  { dias: 30, rotulo: "30 dias" },
  { dias: 90, rotulo: "90 dias" },
  { dias: 365, rotulo: "12 meses" },
];
const CHAVE_PERIODO = "lajecad.painel.dias";

function lerPeriodo(): number {
  try {
    const v = Number(localStorage.getItem(CHAVE_PERIODO));
    return PERIODOS.some((p) => p.dias === v) ? v : 90;
  } catch {
    return 90;
  }
}

/** Link do WhatsApp para o telefone do cliente (Brasil), ou null se não houver número. */
function whatsapp(telefone: string, mensagem: string): string | null {
  let digitos = telefone.replace(/\D/g, "");
  if (digitos.length < 10) return null;
  if (digitos.length <= 11) digitos = `55${digitos}`;
  return `https://wa.me/${digitos}?text=${encodeURIComponent(mensagem)}`;
}

function Variacao({ atual, anterior, rotulo }: { atual: number; anterior: number; rotulo: string }) {
  if (!anterior) return <span className="variacao neutra">sem base no período anterior</span>;
  const v = (atual - anterior) / anterior;
  const sobe = v >= 0;
  return (
    <span className={`variacao ${sobe ? "sobe" : "desce"}`}>
      <span aria-hidden="true">{sobe ? "▲" : "▼"}</span> {sobe ? "+" : ""}
      {(v * 100).toLocaleString("pt-BR", { maximumFractionDigits: 0 })}% vs {rotulo} anteriores
    </span>
  );
}

export function Painel() {
  const { perfil, pode } = useSessao();
  const [dias, setDias] = useState(lerPeriodo);
  const [d, setD] = useState<DadosPainel | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState("");

  useEffect(() => {
    setCarregando(true);
    api
      .get<DadosPainel>(`/api/painel?dias=${dias}`)
      .then((r) => {
        setD(r);
        setErro("");
      })
      .catch((e) => setErro(e.message))
      .finally(() => setCarregando(false));
    try {
      localStorage.setItem(CHAVE_PERIODO, String(dias));
    } catch {
      /* sem armazenamento: o período volta ao padrão na próxima visita */
    }
  }, [dias]);

  const rotuloPeriodo = PERIODOS.find((p) => p.dias === dias)!.rotulo;
  const podeOrcar = pode("orcamentos.editar");
  const nomeCurto = perfil?.usuario.nome.split(" ")[0];

  return (
    <>
      <header className="topo">
        <div>
          <h1>Olá, {nomeCurto}</h1>
          <p className="sub">{perfil?.empresa?.nome}</p>
        </div>
        {podeOrcar && <Link to="/orcamentos/rapido" className="botao primario">Orçamento rápido</Link>}
      </header>

      <nav className="atalhos" aria-label="Atalhos">
        {podeOrcar && (
          <Link to="/orcamentos/rapido" className="atalho">
            <strong>Orçamento rápido</strong>
            <span>Cômodos e medidas, sem planta: preço na hora</span>
          </Link>
        )}
        {podeOrcar && (
          <Link to="/orcamentos/novo" className="atalho">
            <strong>Orçamento pela planta</strong>
            <span>Enviar o DXF e paginar as lajes no desenho</span>
          </Link>
        )}
        <Link to="/projetos" className="atalho">
          <strong>Projetos (OF)</strong>
          <span>
            {d ? `${d.tecnico.ofs_abertas} em aberto` : "Ordens de fabricação"}
            {d?.cota.limite != null && ` · restam ${d.cota.restantes} de ${d.cota.limite} no mês`}
          </span>
        </Link>
        <Link to="/logistica" className="atalho">
          <strong>Logística</strong>
          <span>
            {d
              ? `${d.logistica.hoje} entrega${d.logistica.hoje === 1 ? "" : "s"} hoje · ${d.logistica.a_programar} a programar`
              : "Entregas e romaneios"}
          </span>
        </Link>
      </nav>

      <div className="filtro-periodo">
        <div className="abas" role="group" aria-label="Período">
          {PERIODOS.map((p) => (
            <button key={p.dias} className={dias === p.dias ? "ativo" : ""} aria-pressed={dias === p.dias} onClick={() => setDias(p.dias)}>
              {p.rotulo}
            </button>
          ))}
        </div>
        {d && <span className="sub">desde {data(`${d.periodo.inicio}T12:00:00`)}</span>}
      </div>

      {erro && <p className="erro bloco-erro">{erro}</p>}
      {!d ? (
        <p className="carregando">Carregando…</p>
      ) : (
        <div className={`painel${carregando ? " recarregando" : ""}`}>
          {d.recentes.length === 0 && <PrimeirosPassos podeOrcar={podeOrcar} podeEquipe={pode("usuarios.gerenciar")} />}

          <section className="indicadores painel-kpis">
            <div className="indicador destaque">
              <span>Vendido</span>
              <strong>{brl(d.kpis.vendido)}</strong>
              <Variacao atual={d.kpis.vendido} anterior={d.kpis.vendido_ant} rotulo={rotuloPeriodo} />
            </div>
            <div className="indicador">
              <span>Orçado</span>
              <strong>{brl(d.kpis.orcado)}</strong>
              <small>{d.kpis.orcamentos} orçamento{d.kpis.orcamentos === 1 ? "" : "s"}</small>
              <Variacao atual={d.kpis.orcado} anterior={d.kpis.orcado_ant} rotulo={rotuloPeriodo} />
            </div>
            <div className="indicador">
              <span>Conversão</span>
              <strong>{pct(d.kpis.conversao)}</strong>
              <small>{d.kpis.decididos ? `${d.kpis.aprovados} aprovados de ${d.kpis.decididos} decididos` : "nenhum orçamento decidido"}</small>
            </div>
            <div className="indicador">
              <span>Ticket médio</span>
              <strong>{d.kpis.ticket_medio === null ? "—" : brl(d.kpis.ticket_medio)}</strong>
              <small>por orçamento aprovado</small>
            </div>
            <div className="indicador">
              <span>Preço médio</span>
              <strong>{d.kpis.preco_m2 === null ? "—" : `${brl(d.kpis.preco_m2)}/m²`}</strong>
              <small>{num(d.kpis.m2_vendido, 0)} m² vendidos</small>
            </div>
          </section>

          <div className="painel-linha largo-estreito">
            <section className="bloco">
              <GraficoColunas
                titulo={`Orçado × vendido por ${d.periodo.agrupamento === "mes" ? "mês" : "semana"}`}
                dados={d.serie}
                series={[
                  { chave: "orcado", nome: "Orçado", classe: "serie-1" },
                  { chave: "vendido", nome: "Vendido", classe: "serie-2" },
                ]}
                formatarEixo={brlCompacto}
                formatarValor={brl}
              />
            </section>
            <section className="bloco">
              <h2>Retomar contato</h2>
              <p className="sub">Enviados há mais de 7 dias sem resposta</p>
              {d.followup.length === 0 ? (
                <p className="vazio-mini">Nenhuma proposta parada. Bom trabalho.</p>
              ) : (
                <ul className="lista-painel">
                  {d.followup.slice(0, 5).map((f) => {
                    const zap = whatsapp(f.telefone, `Olá, ${f.cliente}! Tudo bem? Estou retomando a proposta ${numeroOrcamento(f.numero)} das lajes. Ficou alguma dúvida?`);
                    return (
                      <li key={f.id}>
                        <div>
                          <Link to={`/orcamentos/${f.id}`}><span className="mono">{numeroOrcamento(f.numero)}</span> {f.cliente}</Link>
                          <span className="sub">{brl(f.total)} · parado há {f.dias} dias</span>
                        </div>
                        {zap && <a className="botao pequeno" href={zap} target="_blank" rel="noreferrer">WhatsApp</a>}
                      </li>
                    );
                  })}
                </ul>
              )}
              {d.followup.length > 5 && (
                <Link to="/orcamentos" className="mais-link">e mais {d.followup.length - 5} propostas paradas</Link>
              )}
            </section>
          </div>

          <div className="painel-linha tres">
            <section className="bloco">
              <h2>Vendedores</h2>
              <p className="sub">Orçamentos criados no período</p>
              {d.vendedores.length === 0 ? (
                <p className="vazio-mini">Sem orçamentos no período.</p>
              ) : (
                <div className="tabela-rolagem">
                  <table className="tabela compacta">
                    <thead><tr><th>Nome</th><th className="dir">Orç.</th><th>Conversão</th><th className="dir">Vendido</th></tr></thead>
                    <tbody>
                      {d.vendedores.map((v) => (
                        <tr key={v.nome}>
                          <td>{v.nome}</td>
                          <td className="dir mono">{v.orcamentos}</td>
                          <td>
                            <span className="medidor" title={`${v.aprovados} aprovados, ${v.perdidos} perdidos`}>
                              <span className="medidor-trilho"><span style={{ width: `${(v.conversao ?? 0) * 100}%` }} /></span>
                              <span className="mono">{pct(v.conversao)}</span>
                            </span>
                          </td>
                          <td className="dir mono">{brlCompacto(v.vendido)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="bloco">
              <h2>Sistemas mais vendidos</h2>
              <p className="sub">m² aprovados no período</p>
              {d.sistemas.length === 0 ? (
                <p className="vazio-mini">Nenhuma venda no período.</p>
              ) : (
                <ul className="barras">
                  {d.sistemas.map((s) => (
                    <li key={s.nome}>
                      <span className="barra-nome">{s.nome}</span>
                      <span className="barra-trilho"><span className="serie-1-fundo" style={{ width: `${(s.area_m2 / d.sistemas[0].area_m2) * 100}%` }} /></span>
                      <span className="barra-valor mono">{num(s.area_m2, 0)} m²</span>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="bloco">
              <h2>Vigotas para produzir</h2>
              <p className="sub">Projetos emitidos ou em produção</p>
              {d.producao.length === 0 ? (
                <p className="vazio-mini">Nenhuma ordem de fabricação em aberto.</p>
              ) : (
                <ul className="lista-producao">
                  {d.producao.map((p) => (
                    <li key={p.nome}>
                      <div className="producao-cabeca">
                        <strong>{p.nome}</strong>
                        <span className="mono">{num(p.total_ml, 0)} m · {p.total_un} un</span>
                      </div>
                      <div className="chips">
                        {p.linhas.slice(0, 6).map((l) => (
                          <span key={l.comprimento_m} className="chip mono">{num(l.comprimento_m)} m × {l.quantidade}</span>
                        ))}
                        {p.linhas.length > 6 && <span className="chip">+{p.linhas.length - 6} medidas</span>}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>

          {(d.logistica.proximas.length > 0 || d.logistica.a_programar > 0) && (
            <section className="bloco">
              <div className="filtros">
                <div>
                  <h2>Próximas entregas</h2>
                  <p className="sub">
                    {d.logistica.a_programar} projeto{d.logistica.a_programar === 1 ? "" : "s"} esperando entrega
                    {d.logistica.atrasadas > 0 && ` · ${d.logistica.atrasadas} atrasada${d.logistica.atrasadas === 1 ? "" : "s"}`}
                  </p>
                </div>
                <Link to="/logistica">Abrir logística</Link>
              </div>
              {d.logistica.proximas.length === 0 ? (
                <p className="vazio-mini">Nenhuma entrega programada.</p>
              ) : (
                <div className="tabela-rolagem">
                  <table className="tabela compacta">
                    <thead><tr><th>Entrega</th><th>Quando</th><th>Cliente</th><th>Cidade</th><th>Veículo</th><th className="dir">Peso</th><th>Situação</th></tr></thead>
                    <tbody>
                      {d.logistica.proximas.map((e) => (
                        <tr key={e.id}>
                          <td className="mono"><Link to={`/logistica/${e.id}`}>{numeroEntrega(e.numero)}</Link></td>
                          <td>{diaAgenda(e.data)} · {PERIODO_ROTULO[e.periodo]}</td>
                          <td>{e.cliente || "—"}</td>
                          <td>{e.cidade || "—"}</td>
                          <td>{e.veiculo ?? "a definir"}{e.motorista && <span className="sub"> · {e.motorista}</span>}</td>
                          <td className="dir mono">{peso(e.peso_kg)}</td>
                          <td><span className={`selo entrega-${e.status}`}>{STATUS_ENTREGA[e.status]}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}

          <div className="painel-linha estreito-largo">
            <section className="bloco">
              <h2>Técnico</h2>
              <dl className="mini-stats">
                <div><dt>Projetos paginados</dt><dd className="mono">{d.tecnico.projetos}</dd></div>
                <div><dt>Ambientes</dt><dd className="mono">{d.tecnico.ambientes}</dd></div>
                <div><dt>Área média</dt><dd className="mono">{d.tecnico.area_media_m2 === null ? "—" : `${num(d.tecnico.area_media_m2, 0)} m²`}</dd></div>
                <div><dt>Maior vão</dt><dd className="mono">{d.tecnico.vao_max_m ? `${num(d.tecnico.vao_max_m)} m` : "—"}</dd></div>
                <div><dt>Projetos emitidos</dt><dd className="mono">{d.tecnico.projetos_emitidos}</dd></div>
                <div><dt>Falta emitir (aprovados)</dt><dd className="mono">{num(d.tecnico.saldo_m2, 0)} m²</dd></div>
              </dl>
              <p className="sub cota-linha">
                {d.cota.limite === null
                  ? `Plano ${PLANO_ROTULO[d.cota.plano]}: projetos ilimitados · ${d.cota.usados} este mês`
                  : `Plano ${PLANO_ROTULO[d.cota.plano]}: ${d.cota.usados} de ${d.cota.limite} projetos este mês · restam ${d.cota.restantes}`}
              </p>
              <h3>Avisos técnicos</h3>
              {d.avisos.length === 0 ? (
                <p className="vazio-mini">Nenhum aviso nos projetos do período.</p>
              ) : (
                <ul className="lista-avisos">
                  {d.avisos.slice(0, 4).map((a) => (
                    <li key={a.id}>
                      <span className="icone-aviso" aria-hidden="true">!</span>
                      <div>
                        <Link to={`/orcamentos/${a.id}`}><span className="mono">{numeroOrcamento(a.numero)}</span> {a.cliente}</Link>
                        <span className="sub">{a.avisos[0]}</span>
                        {a.total_avisos > 1 && <span className="sub">e mais {a.total_avisos - 1} aviso{a.total_avisos > 2 ? "s" : ""}</span>}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="bloco">
              <div className="filtros">
                <h2>Últimos projetos</h2>
                <Link to="/orcamentos">Ver todos</Link>
              </div>
              {d.recentes.length === 0 ? (
                <p className="vazio-mini">Os projetos aparecem aqui depois do primeiro orçamento.</p>
              ) : (
                <div className="tabela-rolagem">
                  <table className="tabela compacta">
                    <thead>
                      <tr><th>Nº</th><th>Cliente</th><th className="dir">Ambientes</th><th className="dir">Área</th><th>Sistemas</th><th className="dir">Maior vão</th><th>Status</th></tr>
                    </thead>
                    <tbody>
                      {d.recentes.map((r) => (
                        <tr key={r.id}>
                          <td className="mono"><Link to={`/orcamentos/${r.id}`}>{numeroOrcamento(r.numero)}</Link></td>
                          <td><Link to={`/orcamentos/${r.id}`}>{r.cliente}</Link>{r.obra && <span className="sub"> · {r.obra}</span>}</td>
                          <td className="dir mono">{r.ambientes || "—"}</td>
                          <td className="dir mono">{num(r.area_m2, 0)} m²</td>
                          <td>{r.sistemas.length ? r.sistemas.join(", ") : "—"}</td>
                          <td className="dir mono">{r.vao_max_m ? `${num(r.vao_max_m)} m` : "—"}</td>
                          <td><span className={`selo ${r.status}`}>{STATUS_ROTULO[r.status]}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
        </div>
      )}
    </>
  );
}

function PrimeirosPassos({ podeOrcar, podeEquipe }: { podeOrcar: boolean; podeEquipe: boolean }) {
  return (
    <section className="bloco primeiros-passos">
      <h2>Primeiros passos</h2>
      <ol>
        <li><Link to="/sistemas">Ajuste os preços</Link> e a tabela técnica dos seus sistemas de laje (os valores iniciais são exemplos).</li>
        {podeOrcar && <li>Faça o primeiro orçamento: <Link to="/orcamentos/rapido">rápido, só com as medidas</Link>, ou <Link to="/orcamentos/novo">pela planta em DXF</Link> (dá para testar com a <Link to="/orcamentos/novo?exemplo=1">planta de exemplo</Link>).</li>}
        {podeEquipe && <li><Link to="/usuarios">Convide sua equipe</Link> e defina o papel de cada pessoa.</li>}
      </ol>
    </section>
  );
}
