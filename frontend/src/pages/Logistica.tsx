import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import {
  diaAgenda, enderecoEmLinha, num, numeroEntrega, numeroProjeto, PERIODO_ROTULO, peso, STATUS_ENTREGA, STATUS_PROJETO,
} from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { EntregaResumo, ProjetoAProgramar } from "../lib/tipos";

type Aba = "programar" | "agenda" | "entregues" | "canceladas";

/** Central da logística: o que falta programar, a agenda de entregas e o histórico. */
export function Logistica() {
  const navegar = useNavigate();
  const { pode } = useSessao();
  const [aba, setAba] = useState<Aba>("agenda");
  const [fila, setFila] = useState<ProjetoAProgramar[] | null>(null);
  const [entregas, setEntregas] = useState<EntregaResumo[] | null>(null);
  const [marcados, setMarcados] = useState<Set<number>>(new Set());
  const [erro, setErro] = useState("");

  useEffect(() => {
    api.get<ProjetoAProgramar[]>("/api/logistica/a-programar").then(setFila).catch((e) => setErro(e.message));
    api.get<EntregaResumo[]>("/api/entregas").then(setEntregas).catch((e) => setErro(e.message));
  }, []);

  const editavel = pode("logistica.editar");
  const agenda = (entregas ?? []).filter((e) => e.status === "programada" || e.status === "em_rota");
  const entregues = (entregas ?? []).filter((e) => e.status === "entregue").reverse();
  const canceladas = (entregas ?? []).filter((e) => e.status === "cancelada").reverse();

  const alternar = (id: number) => {
    const n = new Set(marcados);
    if (n.has(id)) n.delete(id);
    else n.add(id);
    setMarcados(n);
  };
  const programar = (ids: number[]) => navegar(`/logistica/nova?projetos=${ids.join(",")}`);
  const pesoMarcado = (fila ?? []).filter((p) => marcados.has(p.id)).reduce((s, p) => s + p.peso_kg, 0);

  const ABAS: { id: Aba; rotulo: string; n?: number }[] = [
    { id: "programar", rotulo: "A programar", n: fila?.length },
    { id: "agenda", rotulo: "Agenda", n: agenda.length },
    { id: "entregues", rotulo: "Entregues" },
    { id: "canceladas", rotulo: "Canceladas" },
  ];

  return (
    <>
      <header className="topo">
        <div>
          <h1>Logística</h1>
          <p className="sub">Entregas dos projetos (OF) até a obra</p>
        </div>
        <div className="acoes">
          <Link to="/logistica/frota" className="botao">Frota & equipe</Link>
        </div>
      </header>

      {erro && <p className="erro bloco-erro">{erro}</p>}
      <div className="abas">
        {ABAS.map((a) => (
          <button key={a.id} className={aba === a.id ? "ativo" : ""} onClick={() => setAba(a.id)}>
            {a.rotulo}{a.n ? ` (${a.n})` : ""}
          </button>
        ))}
      </div>

      {aba === "programar" && (
        <section className="bloco">
          {!fila ? (
            <p className="carregando">Carregando…</p>
          ) : fila.length === 0 ? (
            <p className="vazio">Todos os projetos já têm entrega. Os próximos aparecem aqui quando forem emitidos.</p>
          ) : (
            <>
              <p className="sub">Marque os projetos que vão no mesmo caminhão (normalmente da mesma obra) e clique em Programar entrega.</p>
              <div className="tabela-rolagem">
                <table className="tabela">
                  <thead>
                    <tr>{editavel && <th />}<th>Projeto</th><th>Cliente</th><th>Cidade</th><th>Produção</th><th className="dir">Área</th><th className="dir">Peso</th>{editavel && <th />}</tr>
                  </thead>
                  <tbody>
                    {fila.map((p) => (
                      <tr key={p.id}>
                        {editavel && (
                          <td><input id={`fila-${p.id}`} type="checkbox" aria-label={`Selecionar ${numeroProjeto(p.numero)}`} checked={marcados.has(p.id)} onChange={() => alternar(p.id)} /></td>
                        )}
                        <td className="num"><Link to={`/projetos/${p.id}`}>{numeroProjeto(p.numero)}</Link></td>
                        <td>{p.cliente}{p.obra && <span className="sub"> · {p.obra}</span>}</td>
                        <td>{p.cidade || "—"}</td>
                        <td><span className={`selo projeto-${p.status}`}>{STATUS_PROJETO[p.status]}</span></td>
                        <td className="dir num">{num(p.area_m2)} m²</td>
                        <td className="dir num">{peso(p.peso_kg)}</td>
                        {editavel && <td><button className="pequeno" onClick={() => programar([p.id])}>Programar</button></td>}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {editavel && marcados.size > 0 && (
                <div className="linha-opcoes">
                  <span className="sub">{marcados.size} projeto{marcados.size === 1 ? "" : "s"} · {peso(pesoMarcado)}</span>
                  <button className="primario" onClick={() => programar([...marcados])}>Programar entrega</button>
                </div>
              )}
            </>
          )}
        </section>
      )}

      {aba === "agenda" && <ListaEntregas entregas={agenda} agrupar vazio="Nenhuma entrega programada. Programe pela aba A programar." />}
      {aba === "entregues" && <ListaEntregas entregas={entregues} vazio="Nenhuma entrega concluída ainda." />}
      {aba === "canceladas" && <ListaEntregas entregas={canceladas} vazio="Nenhuma entrega cancelada." />}
    </>
  );
}

function ListaEntregas({ entregas, agrupar = false, vazio }: { entregas: EntregaResumo[]; agrupar?: boolean; vazio: string }) {
  if (entregas.length === 0) return <section className="bloco"><p className="vazio">{vazio}</p></section>;
  const grupos: [string, EntregaResumo[]][] = [];
  for (const e of entregas) {
    const chave = agrupar ? e.data : "todas";
    const g = grupos.find(([k]) => k === chave);
    if (g) g[1].push(e);
    else grupos.push([chave, [e]]);
  }
  const hoje = new Date().toISOString().slice(0, 10);

  return (
    <div className="agenda">
      {grupos.map(([dia, lista]) => (
        <section key={dia} className="bloco">
          {agrupar && (
            <h2 className={dia < hoje ? "atrasado" : ""}>
              {diaAgenda(dia)}{dia < hoje && " · atrasada"}
              <span className="sub"> · {lista.length} entrega{lista.length === 1 ? "" : "s"} · {peso(lista.reduce((s, e) => s + e.peso_kg, 0))}</span>
            </h2>
          )}
          <ul className="lista-entregas">
            {lista.map((e) => {
              const cap = e.veiculo?.capacidade_kg ?? 0;
              return (
                <li key={e.id}>
                  <Link to={`/logistica/${e.id}`} className="entrega-linha">
                    <span className="num entrega-num">{numeroEntrega(e.numero)}</span>
                    <span className="entrega-principal">
                      <strong>{e.cliente || "—"}</strong>
                      <span className="sub">{enderecoEmLinha(e.endereco) || "Endereço não informado"}</span>
                    </span>
                    <span className="entrega-meta entrega-quando">
                      <span>{agrupar ? PERIODO_ROTULO[e.periodo] : e.data.split("-").reverse().join("/")}</span>
                      <span className="sub">{e.veiculo ? `${e.veiculo.nome}${e.veiculo.placa ? ` · ${e.veiculo.placa}` : ""}` : "Sem veículo"}</span>
                    </span>
                    <span className="entrega-meta entrega-equipe">
                      <span>{e.motorista?.nome ?? "Sem motorista"}</span>
                      <span className="sub">{e.projetos.map((p) => numeroProjeto(p.numero)).join(", ")}</span>
                    </span>
                    <span className={`entrega-peso num${cap && e.peso_kg > cap ? " acima" : ""}`}>{peso(e.peso_kg)}</span>
                    <span className={`selo entrega-${e.status}`}>{STATUS_ENTREGA[e.status]}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </section>
      ))}
    </div>
  );
}
