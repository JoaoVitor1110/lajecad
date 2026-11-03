import { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import type { ClienteDoOrcamento, ClienteResumo } from "../lib/tipos";

interface Props {
  id: string;
  valor: ClienteDoOrcamento;
  aoMudar: (v: ClienteDoOrcamento) => void;
}

/**
 * Nome do cliente com sugestões do cadastro: escolher um preenche telefone e cidade e liga o orçamento a ele.
 * Digitar um nome novo também funciona; o cliente é criado ao salvar o orçamento.
 */
export function CampoCliente({ id, valor, aoMudar }: Props) {
  const [sugestoes, setSugestoes] = useState<ClienteResumo[]>([]);
  const [aberto, setAberto] = useState(false);
  const [destaque, setDestaque] = useState(0);
  const pedido = useRef(0);

  useEffect(() => {
    const termo = valor.cliente.trim();
    const meu = ++pedido.current; // descarta a busca em andamento, inclusive quando o campo fica vazio
    if (termo.length < 2 || valor.cliente_id) {
      setSugestoes([]);
      return;
    }
    const t = setTimeout(() => {
      api.get<ClienteResumo[]>(`/api/clientes?q=${encodeURIComponent(termo)}&limite=8`).then((r) => {
        if (meu === pedido.current) {
          setSugestoes(r);
          setDestaque(0);
        }
      }).catch(() => meu === pedido.current && setSugestoes([]));
    }, 250);
    return () => clearTimeout(t);
  }, [valor.cliente, valor.cliente_id]);

  const escolher = (c: ClienteResumo) => {
    aoMudar({ ...valor, cliente: c.nome, telefone: c.telefone || valor.telefone, cidade: c.cidade || valor.cidade, cliente_id: c.id });
    setAberto(false);
  };
  const mostrar = aberto && sugestoes.length > 0;

  return (
    <div className="campo-cliente">
      <input
        id={id}
        value={valor.cliente}
        autoComplete="off"
        role="combobox"
        aria-expanded={mostrar}
        aria-controls={`${id}-lista`}
        aria-autocomplete="list"
        placeholder="Nome ou empresa"
        onChange={(e) => {
          // mudou o nome: deixa de ser o cliente escolhido na lista
          aoMudar({ ...valor, cliente: e.target.value, cliente_id: null });
          setAberto(true);
        }}
        onFocus={() => setAberto(true)}
        onBlur={() => setTimeout(() => setAberto(false), 150)}
        onKeyDown={(e) => {
          if (!mostrar) return;
          if (e.key === "ArrowDown") { e.preventDefault(); setDestaque((destaque + 1) % sugestoes.length); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setDestaque((destaque - 1 + sugestoes.length) % sugestoes.length); }
          else if (e.key === "Enter") { e.preventDefault(); escolher(sugestoes[destaque]); }
          else if (e.key === "Escape") setAberto(false);
        }}
      />
      {valor.cliente_id && <span className="campo-cliente-ok" title="Ligado ao cadastro de clientes">cliente cadastrado</span>}
      {mostrar && (
        <ul className="campo-cliente-lista" id={`${id}-lista`} role="listbox">
          {sugestoes.map((c, i) => (
            <li key={c.id} role="option" aria-selected={i === destaque}
              onMouseDown={(e) => { e.preventDefault(); escolher(c); }} onMouseEnter={() => setDestaque(i)}>
              <strong>{c.nome}</strong>
              <span className="sub">{[c.telefone, c.cidade, c.orcamentos ? `${c.orcamentos} orçamento${c.orcamentos === 1 ? "" : "s"}` : ""].filter(Boolean).join(" · ")}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
