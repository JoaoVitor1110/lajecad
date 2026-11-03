import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ProjetoDocumento } from "../components/ProjetoDocumento";
import { api } from "../lib/api";
import { data, dataCurta, num, numeroEntrega, numeroOrcamento, numeroProjeto, PLANO_ROTULO, STATUS_ENTREGA, STATUS_PROJETO } from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { Cota, ProjetoCompleto, ProjetoResumo, StatusProjeto } from "../lib/tipos";
import { BotaoConfirmar } from "../components/BotaoConfirmar";
import { Historico } from "../components/Historico";

const FILTROS: (StatusProjeto | "abertos" | "todos")[] = ["abertos", "emitido", "em_producao", "produzido", "entregue", "cancelado", "todos"];
const ROTULO_FILTRO: Record<string, string> = { abertos: "Em aberto", todos: "Todos", ...STATUS_PROJETO };

/** Lista de projetos (ordens de fabricação) da fábrica. */
export function Projetos() {
  const [lista, setLista] = useState<ProjetoResumo[] | null>(null);
  const [cota, setCota] = useState<Cota | null>(null);
  const [filtro, setFiltro] = useState<(typeof FILTROS)[number]>("abertos");
  const [erro, setErro] = useState("");

  useEffect(() => {
    api.get<ProjetoResumo[]>("/api/projetos").then(setLista).catch((e) => setErro(e.message));
    api.get<Cota>("/api/projetos/cota").then(setCota).catch(() => {}); // a cota é só um detalhe do topo
  }, []);

  const visiveis = (lista ?? []).filter((p) =>
    filtro === "todos" ? true : filtro === "abertos" ? p.status === "emitido" || p.status === "em_producao" : p.status === filtro);

  return (
    <>
      <header className="topo">
        <div>
          <h1>Projetos</h1>
          <p className="sub">
            Ordens de fabricação ·{" "}
            {cota && (cota.limite === null
              ? `${cota.usados} emitidos este mês`
              : `${cota.usados} de ${cota.limite} emitidos este mês (plano ${PLANO_ROTULO[cota.plano]})`)}
          </p>
        </div>
      </header>
      <div className="abas">
        {FILTROS.map((f) => (
          <button key={f} className={filtro === f ? "ativo" : ""} onClick={() => setFiltro(f)}>{ROTULO_FILTRO[f]}</button>
        ))}
      </div>
      {erro && <p className="erro bloco-erro">{erro}</p>}
      <section className="bloco">
        {!lista ? (
          erro ? null : <p className="carregando">Carregando…</p>
        ) : visiveis.length === 0 ? (
          <p className="vazio">
            {lista.length === 0 ? "Nenhum projeto emitido ainda. Abra um orçamento aprovado e clique em Emitir projeto." : "Nenhum projeto nesta situação."}
          </p>
        ) : (
          <div className="tabela-rolagem">
            <table className="tabela">
              <thead>
                <tr><th>Projeto</th><th>Cliente</th><th>Orçamento</th><th className="dir">Ambientes</th><th className="dir">Área</th><th>Emitido</th><th>Situação</th></tr>
              </thead>
              <tbody>
                {visiveis.map((p) => (
                  <tr key={p.id}>
                    <td className="num"><Link to={`/projetos/${p.id}`}>{numeroProjeto(p.numero)}</Link></td>
                    <td><Link to={`/projetos/${p.id}`}>{p.cliente}</Link>{p.obra && <span className="sub"> · {p.obra}</span>}</td>
                    <td className="num"><Link to={`/orcamentos/${p.orcamento_id}`}>{numeroOrcamento(p.orcamento_numero)}</Link></td>
                    <td className="dir num">{p.ambientes}</td>
                    <td className="dir num">{num(p.area_m2)} m²</td>
                    <td>{data(p.criado_em)}{p.autor && <span className="sub"> · {p.autor}</span>}</td>
                    <td><span className={`selo projeto-${p.status}`}>{STATUS_PROJETO[p.status]}</span></td>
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

const ACOES: Record<StatusProjeto, { para: StatusProjeto; rotulo: string; perigo?: boolean }[]> = {
  emitido: [{ para: "em_producao", rotulo: "Iniciar produção" }, { para: "cancelado", rotulo: "Cancelar projeto", perigo: true }],
  em_producao: [
    { para: "produzido", rotulo: "Marcar como produzido" },
    { para: "emitido", rotulo: "Voltar para emitido" },
    { para: "cancelado", rotulo: "Cancelar projeto", perigo: true },
  ],
  produzido: [{ para: "em_producao", rotulo: "Reabrir produção" }, { para: "cancelado", rotulo: "Cancelar projeto", perigo: true }],
  entregue: [],
  cancelado: [],
};

/** Projeto (ordem de fabricação) pronto para imprimir, com as mudanças de situação da produção. */
export function ProjetoDetalhe() {
  const { id } = useParams();
  const navegar = useNavigate();
  const { pode } = useSessao();
  const [p, setP] = useState<ProjetoCompleto | null>(null);
  const [erro, setErro] = useState("");

  useEffect(() => {
    api.get<ProjetoCompleto>(`/api/projetos/${id}`).then(setP).catch((e) => setErro(e.message));
  }, [id]);

  if (!p) return erro ? <p className="erro bloco-erro">{erro}</p> : <p className="carregando">Carregando…</p>;

  async function mudar(status: StatusProjeto) {
    setErro("");
    try {
      const r = await api.patch<ProjetoResumo>(`/api/projetos/${p!.id}/status`, { status });
      setP({ ...p!, status: r.status, status_em: r.status_em });
      if (status === "cancelado") navegar(`/orcamentos/${p!.orcamento_id}`);
    } catch (e) {
      setErro((e as Error).message);
    }
  }

  return (
    <>
      <header className="topo nao-imprimir">
        <div>
          <p className="migalha">
            <Link to="/projetos">Projetos</Link> / {numeroProjeto(p.numero)} · <Link to={`/orcamentos/${p.orcamento_id}`}>orçamento {numeroOrcamento(p.orcamento_numero)}</Link>
          </p>
          <h1>{p.cliente}</h1>
        </div>
        <div className="acoes">
          <span className={`selo projeto-${p.status}`}>{STATUS_PROJETO[p.status]}</span>
          {p.entrega ? (
            <Link to={`/logistica/${p.entrega.id}`} className="botao">
              Entrega {numeroEntrega(p.entrega.numero)} · {STATUS_ENTREGA[p.entrega.status]} · {dataCurta(p.entrega.data)}
            </Link>
          ) : (
            pode("logistica.editar") && p.status !== "cancelado" && (
              <Link to={`/logistica/nova?projetos=${p.id}`} className="botao">Programar entrega</Link>
            )
          )}
          {/* projeto que já está numa entrega só é cancelado depois de tirar da entrega */}
          {pode("projetos.emitir") && ACOES[p.status].filter((a) => !(p.entrega && a.para === "cancelado")).map((a) => (
            a.perigo ? (
              <BotaoConfirmar key={a.para} rotulo={a.rotulo} pergunta="Cancelar este projeto? A área volta para o saldo do orçamento."
                confirmar="Sim, cancelar" aoConfirmar={() => mudar(a.para)} />
            ) : (
              <button key={a.para} onClick={() => mudar(a.para)}>{a.rotulo}</button>
            )
          ))}
          <button className="primario" onClick={() => window.print()}>Imprimir projeto</button>
        </div>
      </header>
      {erro && <p className="erro bloco-erro nao-imprimir">{erro}</p>}
      <ProjetoDocumento projeto={p} />
      <Historico key={p.status} entidade="projeto" id={p.id} />
    </>
  );
}
