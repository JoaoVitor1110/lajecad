import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { PlantaSVG, type EstiloAmbiente } from "../components/PlantaSVG";
import { api } from "../lib/api";
import { corSistema, num, numeroOrcamento, numeroProjeto, PLANO_ROTULO } from "../lib/formato";
import type { Cota, OrcamentoCompleto, ProjetoCompleto } from "../lib/tipos";

/** Escolhe quais ambientes do orçamento entram neste projeto (ordem de fabricação). */
export function EmitirProjeto() {
  const { id } = useParams();
  const navegar = useNavigate();
  const [o, setO] = useState<OrcamentoCompleto | null>(null);
  const [cota, setCota] = useState<Cota | null>(null);
  const [marcados, setMarcados] = useState<Set<string>>(new Set());
  const [observacoes, setObservacoes] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    api.get<OrcamentoCompleto>(`/api/orcamentos/${id}`).then((r) => {
      setO(r);
      setMarcados(new Set(r.dados.paginacao.paineis.filter((p) => !(p.id in r.situacao.paineis_emitidos)).map((p) => p.id)));
    }).catch((e) => setErro(e.message));
    api.get<Cota>("/api/projetos/cota").then(setCota).catch(() => {}); // sem a cota a tela funciona (o servidor confere)
  }, [id]);

  if (!o) return erro ? <p className="erro bloco-erro">{erro}</p> : <p className="carregando">Carregando…</p>;

  const emitidos = o.situacao.paineis_emitidos;
  const paineis = o.dados.paginacao.paineis;
  const nomeSistema = (sid: number) => o.dados.sistemas.find((s) => s.id === sid)?.nome ?? `Sistema ${sid}`;
  const selecionados = paineis.filter((p) => marcados.has(p.id));
  const area = selecionados.reduce((s, p) => s + p.resultado.area_m2, 0);
  const vigotas = selecionados.reduce((s, p) => s + p.resultado.quantitativos.vigotas_un, 0);
  const semCota = cota?.restantes === 0;

  const alternar = (pid: string) => {
    if (pid in emitidos) return;
    const n = new Set(marcados);
    if (n.has(pid)) n.delete(pid);
    else n.add(pid);
    setMarcados(n);
  };

  const estilos: Record<string, EstiloAmbiente> = {};
  for (const p of paineis) {
    if (marcados.has(p.id)) estilos[p.id] = { cor: corSistema(p.sistema_id), selecionado: true };
    else if (p.id in emitidos) estilos[p.id] = { rotulo: `já no ${numeroProjeto(emitidos[p.id])}` };
  }

  async function emitir() {
    setErro("");
    setEnviando(true);
    try {
      const p = await api.post<ProjetoCompleto>("/api/projetos", { orcamento_id: o!.id, paineis: [...marcados], observacoes });
      navegar(`/projetos/${p.id}`);
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <>
      <header className="topo">
        <div>
          <p className="migalha"><Link to={`/orcamentos/${o.id}`}>Orçamento {numeroOrcamento(o.numero)}</Link> · {o.cliente}</p>
          <h1>Emitir projeto</h1>
          <p className="sub">O projeto é a ordem de fabricação. Emita tudo de uma vez ou por partes (ex.: térreo agora, superior depois).</p>
        </div>
      </header>

      {cota && (
        <p className={semCota ? "aviso" : "sub"}>
          {cota.limite === null
            ? `Plano ${PLANO_ROTULO[cota.plano]}: projetos ilimitados (${cota.usados} este mês).`
            : semCota
              ? `O plano ${PLANO_ROTULO[cota.plano]} permite ${cota.limite} projetos por mês e todos já foram emitidos. Fale com o LajeCAD para mudar de plano.`
              : `Restam ${cota.restantes} de ${cota.limite} projetos este mês (plano ${PLANO_ROTULO[cota.plano]}).`}
        </p>
      )}
      {erro && <p className="erro bloco-erro">{erro}</p>}

      <section className={o.dados.planta ? "grade-planta" : ""}>
        {o.dados.planta && (
          <div className="bloco">
            <PlantaSVG planta={o.dados.planta} estilos={estilos} aoClicarAmbiente={(a) => alternar(a.id)} />
          </div>
        )}
        <div className="bloco painel-lateral">
          <h2>Ambientes</h2>
          <ul className="lista-ambientes">
            {paineis.map((p) => {
              const ja = emitidos[p.id];
              return (
                <li key={p.id} className={marcados.has(p.id) ? "marcado" : ja ? "emitido" : ""}>
                  <label className="check">
                    <input id={`em-${p.id}`} type="checkbox" checked={marcados.has(p.id)} disabled={!!ja} onChange={() => alternar(p.id)} />
                    <span className="amb-cor" style={{ background: marcados.has(p.id) ? corSistema(p.sistema_id) : "transparent" }} />
                    <span className="amb-nome">{p.nome}<span className="sub"> · {nomeSistema(p.sistema_id)}</span></span>
                    <span className="num">{ja ? `já no ${numeroProjeto(ja)}` : `${num(p.resultado.area_m2)} m²`}</span>
                  </label>
                </li>
              );
            })}
          </ul>
          <label>
            Observações para a produção
            <textarea id="em-obs" rows={3} value={observacoes} onChange={(e) => setObservacoes(e.target.value)} placeholder="Ex.: entregar junto com o térreo; cliente retira na fábrica" />
          </label>
          <p className="total-linha">
            <span>{selecionados.length} ambiente{selecionados.length === 1 ? "" : "s"} · {vigotas} vigotas</span>
            <strong className="num">{num(area)} m²</strong>
          </p>
          <p className="sub">Depois deste, faltam {num(o.situacao.saldo_m2 - area)} m² para emitir.</p>
        </div>
      </section>

      <footer className="rodape-acoes">
        <Link to={`/orcamentos/${o.id}`} className="botao">Voltar</Link>
        <button type="button" className="primario" disabled={selecionados.length === 0 || enviando || semCota} onClick={emitir}>
          {enviando ? "Emitindo…" : "Emitir projeto"}
        </button>
      </footer>
    </>
  );
}
