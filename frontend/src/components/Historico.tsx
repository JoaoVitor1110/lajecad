import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { dataHora } from "../lib/formato";
import type { Evento } from "../lib/tipos";

/** Linha do tempo de um orçamento, projeto, entrega ou cliente: quem fez o quê e quando. */
export function Historico({ entidade, id, atualizar = 0 }: { entidade: string; id: number; atualizar?: number }) {
  const [eventos, setEventos] = useState<Evento[] | null>(null);
  const [todos, setTodos] = useState(false);

  useEffect(() => {
    api.get<Evento[]>(`/api/historico/${entidade}/${id}`).then(setEventos).catch(() => setEventos([]));
  }, [entidade, id, atualizar]);

  if (!eventos || eventos.length === 0) return null;
  const visiveis = todos ? eventos : eventos.slice(0, 6);
  return (
    <section className="bloco historico nao-imprimir">
      <h2>Histórico</h2>
      <ol className="lista-historico">
        {visiveis.map((e) => (
          <li key={e.id}>
            <span className="historico-quando">{dataHora(e.criado_em)}</span>
            <span>{e.resumo}</span>
            <span className="sub">{e.usuario || "—"}</span>
          </li>
        ))}
      </ol>
      {eventos.length > 6 && (
        <button type="button" className="link" onClick={() => setTodos(!todos)}>
          {todos ? "Mostrar menos" : `Mostrar todos (${eventos.length})`}
        </button>
      )}
    </section>
  );
}
