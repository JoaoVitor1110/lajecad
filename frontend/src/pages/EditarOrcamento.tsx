import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../lib/api";
import type { OrcamentoCompleto } from "../lib/tipos";
import { NovoOrcamento } from "./NovoOrcamento";
import { OrcamentoRapido } from "./OrcamentoRapido";

/** Abre o orçamento salvo no mesmo formulário em que foi feito (rápido ou pela planta). */
export function EditarOrcamento() {
  const { id } = useParams();
  const [o, setO] = useState<OrcamentoCompleto | null>(null);
  const [erro, setErro] = useState("");

  useEffect(() => {
    api.get<OrcamentoCompleto>(`/api/orcamentos/${id}`).then(setO).catch((e) => setErro(e.message));
  }, [id]);

  if (erro) return <p className="erro bloco-erro">{erro}</p>;
  if (!o) return <p className="carregando">Carregando…</p>;
  if (o.situacao?.projetos?.some((p) => p.status !== "cancelado")) {
    return (
      <section className="bloco">
        <p>Este orçamento já tem projeto emitido. Cancele o projeto para poder alterar o orçamento.</p>
        <Link to={`/orcamentos/${o.id}`}>Voltar ao orçamento</Link>
      </section>
    );
  }
  return o.dados.tipo === "rapido" ? <OrcamentoRapido existente={o} /> : <NovoOrcamento existente={o} />;
}
