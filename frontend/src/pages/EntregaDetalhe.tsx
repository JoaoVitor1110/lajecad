import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { CabecalhoDocumento } from "../components/CabecalhoDocumento";
import { api } from "../lib/api";
import {
  dataCurta, dataHora, enderecoEmLinha, num, numeroEntrega, numeroProjeto, PERIODO_ROTULO, peso, STATUS_ENTREGA,
} from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { EntregaCompleta, StatusEntrega } from "../lib/tipos";
import { BotaoConfirmar } from "../components/BotaoConfirmar";
import { Historico } from "../components/Historico";

const CATEGORIAS: Record<string, string> = { vigotas: "Vigotas", blocos: "Blocos de enchimento", tela: "Tela soldada", escoras: "Escoras" };

/** Romaneio de entrega e as mudanças de situação (saiu para entrega, entregue, cancelada). */
export function EntregaDetalhe() {
  const { id } = useParams();
  const { pode } = useSessao();
  const [e, setE] = useState<EntregaCompleta | null>(null);
  const [erro, setErro] = useState("");
  const [baixa, setBaixa] = useState(false);
  const [recebidoPor, setRecebidoPor] = useState("");

  const carregar = () => api.get<EntregaCompleta>(`/api/entregas/${id}`).then(setE).catch((x) => setErro(x.message));
  useEffect(() => {
    carregar();
  }, [id]);

  if (!e) return erro ? <p className="erro bloco-erro">{erro}</p> : <p className="carregando">Carregando…</p>;

  async function mudar(status: StatusEntrega) {
    setErro("");
    try {
      await api.patch(`/api/entregas/${e!.id}/status`, { status, recebido_por: recebidoPor });
      setBaixa(false);
      await carregar();
    } catch (x) {
      setErro((x as Error).message);
    }
  }

  const editavel = pode("logistica.editar");
  const linhaEndereco = enderecoEmLinha(e.endereco);
  const mapa = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent([linhaEndereco, e.endereco.cep].filter(Boolean).join(", "))}`;
  const cap = e.veiculo?.capacidade_kg ?? 0;
  const porCategoria = Object.keys(CATEGORIAS)
    .map((c) => ({ c, itens: e.itens.filter((i) => i.categoria === c) }))
    .filter((g) => g.itens.length);

  return (
    <>
      <header className="topo nao-imprimir">
        <div>
          <p className="migalha"><Link to="/logistica">Logística</Link> / {numeroEntrega(e.numero)}</p>
          <h1>{e.cliente || "Entrega"}</h1>
        </div>
        <div className="acoes">
          <span className={`selo entrega-${e.status}`}>{STATUS_ENTREGA[e.status]}</span>
          {editavel && e.status === "programada" && <Link to={`/logistica/${e.id}/editar`} className="botao">Reprogramar</Link>}
          {editavel && e.status === "programada" && <button onClick={() => mudar("em_rota")}>Saiu para entrega</button>}
          {editavel && (e.status === "programada" || e.status === "em_rota") && (
            <button className="primario" onClick={() => setBaixa(true)}>Dar baixa: entregue</button>
          )}
          {editavel && e.status === "em_rota" && <button onClick={() => mudar("programada")}>Voltar para programada</button>}
          {editavel && e.status === "entregue" && <button onClick={() => mudar("em_rota")}>Desfazer baixa</button>}
          {editavel && (e.status === "programada" || e.status === "em_rota") && (
            <BotaoConfirmar rotulo="Cancelar entrega" pergunta="Cancelar esta entrega? Os projetos voltam para a fila." confirmar="Sim, cancelar" aoConfirmar={() => mudar("cancelada")} />
          )}
          <button onClick={() => window.print()}>Imprimir romaneio</button>
        </div>
      </header>

      {erro && <p className="erro bloco-erro nao-imprimir">{erro}</p>}
      {baixa && (
        <section className="bloco baixa nao-imprimir">
          <label>
            Quem recebeu na obra
            <input id="recebido-por" value={recebidoPor} onChange={(x) => setRecebidoPor(x.target.value)} placeholder="Nome de quem conferiu e assinou" autoFocus />
          </label>
          <div className="acoes">
            <button className="primario" onClick={() => mudar("entregue")}>Confirmar entrega</button>
            <button onClick={() => setBaixa(false)}>Voltar</button>
          </div>
          <p className="sub">Os projetos desta entrega passam para a situação Entregue.</p>
        </section>
      )}
      {linhaEndereco && (
        <p className="nao-imprimir"><a href={mapa} target="_blank" rel="noreferrer">Abrir o endereço no mapa</a></p>
      )}

      <article className="proposta romaneio">
        <CabecalhoDocumento
          fabrica={e.fabrica}
          logoUrl={e.logo_url}
          titulo="Romaneio de entrega"
          numero={numeroEntrega(e.numero)}
          linhas={[`${dataCurta(e.data)} · ${PERIODO_ROTULO[e.periodo]}`, ...(e.status === "entregue" ? [`Entregue em ${dataHora(e.entregue_em)}`] : [])]}
        />

        <section className="proposta-cliente">
          <div><span>Cliente</span><strong>{e.cliente || "—"}</strong></div>
          <div><span>Obra</span><strong>{e.obra || "—"}</strong></div>
          <div><span>Recebe na obra</span><strong>{e.contato_nome || "—"}</strong></div>
          <div><span>Telefone</span><strong>{e.contato_telefone || "—"}</strong></div>
        </section>

        <section className="romaneio-linha">
          <div>
            <h3>Endereço</h3>
            <p><strong>{linhaEndereco || "Não informado"}</strong></p>
            {e.endereco.cep && <p>CEP {e.endereco.cep}</p>}
            {e.endereco.complemento && <p>{e.endereco.complemento}</p>}
          </div>
          <div>
            <h3>Transporte</h3>
            <p><strong>{e.veiculo ? `${e.veiculo.nome}${e.veiculo.placa ? ` · ${e.veiculo.placa}` : ""}` : "Veículo a definir"}</strong></p>
            <p>Motorista: {e.motorista?.nome ?? "a definir"}</p>
            {e.ajudantes_nomes.length > 0 && <p>Ajudantes: {e.ajudantes_nomes.join(", ")}</p>}
          </div>
          <div>
            <h3>Projetos (OF)</h3>
            {e.projetos.map((p) => (
              <p key={p.id}>
                <Link to={`/projetos/${p.id}`} className="num">{numeroProjeto(p.numero)}</Link> · {num(p.area_m2)} m²
                <span className="sub"> · <Link to={`/orcamentos/${p.orcamento_id}`}>orçamento</Link></span>
              </p>
            ))}
          </div>
        </section>

        <section>
          <h3>Carga</h3>
          <div className="tabela-rolagem">
            <table className="tabela compacta tabela-producao">
              <thead>
                <tr><th>Item</th><th>OF</th><th className="dir">Qtd.</th><th>Un.</th><th className="dir">Peso</th><th className="centro">Carregado</th><th className="centro">Conferido na obra</th></tr>
              </thead>
              {porCategoria.map((g) => (
                <tbody key={g.c}>
                  <tr className="grupo"><td colSpan={7}>{CATEGORIAS[g.c]}</td></tr>
                  {g.itens.map((i, n) => (
                    <tr key={n}>
                      <td>{i.descricao}</td>
                      <td className="num">{numeroProjeto(i.projeto_numero)}</td>
                      <td className="dir num">{num(i.quantidade, i.quantidade % 1 ? 2 : 0)}</td>
                      <td>{i.unidade}</td>
                      <td className="dir num">{peso(i.peso_kg)}</td>
                      <td className="centro"><span className="caixa-marcar" aria-hidden="true" /></td>
                      <td className="centro"><span className="caixa-marcar" aria-hidden="true" /></td>
                    </tr>
                  ))}
                </tbody>
              ))}
              <tfoot>
                <tr className="total">
                  <td colSpan={4}>Peso total{cap ? ` · capacidade do veículo ${peso(cap)}` : ""}</td>
                  <td className="dir num">{peso(e.peso_kg)}</td>
                  <td colSpan={2} />
                </tr>
              </tfoot>
            </table>
          </div>
          {cap > 0 && e.peso_kg > cap && <p className="aviso aviso-doc">A carga passa da capacidade do veículo.</p>}
        </section>

        {e.observacoes && (
          <section>
            <h3>Observações</h3>
            <p>{e.observacoes}</p>
          </section>
        )}

        <section className="recebimento">
          <h3>Recebimento</h3>
          <p>Declaro que recebi o material acima em perfeitas condições.</p>
          <div className="assinaturas">
            <div><span>{e.recebido_por}</span>Nome de quem recebeu</div>
            <div><span />Documento (RG ou CPF)</div>
            <div><span />Data, hora e assinatura</div>
          </div>
        </section>
        <p className="sub nao-imprimir">Programada {e.autor ? `por ${e.autor} ` : ""}em {dataHora(e.criado_em)}</p>
      </article>
      <Historico key={`${e.status}-${e.data}`} entidade="entrega" id={e.id} />
    </>
  );
}
