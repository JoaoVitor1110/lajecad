import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { dataHora } from "../lib/formato";
import type { Evento } from "../lib/tipos";

const FILTROS: { id: Evento["entidade"] | ""; rotulo: string }[] = [
  { id: "", rotulo: "Tudo" },
  { id: "orcamento", rotulo: "Orçamentos" },
  { id: "projeto", rotulo: "Projetos" },
  { id: "entrega", rotulo: "Entregas" },
  { id: "cliente", rotulo: "Clientes" },
  { id: "sistema", rotulo: "Preços" },
  { id: "usuario", rotulo: "Usuários" },
  { id: "configuracao", rotulo: "Configurações" },
  { id: "assinatura", rotulo: "Assinatura" },
];

const LINK: Partial<Record<Evento["entidade"], string>> = {
  orcamento: "/orcamentos/", projeto: "/projetos/", entrega: "/logistica/", cliente: "/clientes/",
};

/** Tudo o que aconteceu na fábrica, do mais novo para o mais antigo. Só para dono e gerente. */
export function Atividade() {
  const [filtro, setFiltro] = useState<Evento["entidade"] | "">("");
  const [eventos, setEventos] = useState<Evento[] | null>(null);
  const [fim, setFim] = useState(false);

  const buscar = (antesDe?: number) =>
    api.get<Evento[]>(`/api/historico?limite=50${filtro ? `&entidade=${filtro}` : ""}${antesDe ? `&antes_de=${antesDe}` : ""}`);

  useEffect(() => {
    setEventos(null);
    buscar().then((r) => {
      setEventos(r);
      setFim(r.length < 50);
    });
  }, [filtro]);

  const mais = async () => {
    const r = await buscar(eventos![eventos!.length - 1].id);
    setEventos([...eventos!, ...r]);
    setFim(r.length < 50);
  };

  return (
    <>
      <header className="topo">
        <div>
          <h1>Atividade</h1>
          <p className="sub">Quem fez o quê e quando: orçamentos, projetos, entregas, preços e usuários</p>
        </div>
      </header>
      <div className="abas">
        {FILTROS.map((f) => (
          <button key={f.id} className={filtro === f.id ? "ativo" : ""} onClick={() => setFiltro(f.id)}>{f.rotulo}</button>
        ))}
      </div>
      <section className="bloco">
        {!eventos ? <p className="carregando">Carregando…</p> : eventos.length === 0 ? <p className="vazio">Nada registrado ainda.</p> : (
          <ol className="lista-historico">
            {eventos.map((e) => {
              const destino = e.entidade_id && LINK[e.entidade] && e.acao !== "excluiu" ? `${LINK[e.entidade]}${e.entidade_id}` : null;
              return (
                <li key={e.id}>
                  <span className="historico-quando">{dataHora(e.criado_em)}</span>
                  <span>{destino ? <Link to={destino}>{e.resumo}</Link> : e.resumo}</span>
                  <span className="sub">{e.usuario || "—"}</span>
                </li>
              );
            })}
          </ol>
        )}
        {eventos && !fim && <button type="button" className="mais-link link" onClick={mais}>Carregar mais</button>}
      </section>
    </>
  );
}
