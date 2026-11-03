import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../lib/api";
import { num, numeroEntrega, numeroProjeto, peso, STATUS_PROJETO } from "../lib/formato";
import type {
  Endereco, EntregaCompleta, Levar, MembroEquipe, Periodo, PreviaCarga, ProjetoAProgramar, Veiculo,
} from "../lib/tipos";

const ENDERECO_VAZIO: Endereco = { cep: "", logradouro: "", numero: "", bairro: "", cidade: "", complemento: "" };
const amanha = () => {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

/** Programar (ou reprogramar) uma entrega: projetos, dia, caminhão, equipe e endereço da obra. */
export function EntregaForm() {
  const { id } = useParams();
  const [params] = useSearchParams();
  const navegar = useNavigate();
  const editando = !!id;

  const [disponiveis, setDisponiveis] = useState<ProjetoAProgramar[]>([]);
  const [veiculos, setVeiculos] = useState<Veiculo[]>([]);
  const [equipe, setEquipe] = useState<MembroEquipe[]>([]);
  const [numero, setNumero] = useState<number | null>(null);

  const [projetos, setProjetos] = useState<number[]>([]);
  const [dataEntrega, setDataEntrega] = useState(amanha());
  const [periodo, setPeriodo] = useState<Periodo>("manha");
  const [veiculoId, setVeiculoId] = useState<number | "">("");
  const [motoristaId, setMotoristaId] = useState<number | "">("");
  const [ajudantes, setAjudantes] = useState<number[]>([]);
  const [endereco, setEndereco] = useState<Endereco>(ENDERECO_VAZIO);
  const [contato, setContato] = useState({ nome: "", telefone: "" });
  const [levar, setLevar] = useState<Levar>({ blocos: true, tela: true, escoras: true });
  const [observacoes, setObservacoes] = useState("");

  const [previa, setPrevia] = useState<PreviaCarga | null>(null);
  const [erro, setErro] = useState("");
  const [buscandoCep, setBuscandoCep] = useState(false);
  const [salvando, setSalvando] = useState(false);
  const pedido = useRef(0);
  const [daEntrega, setDaEntrega] = useState<Set<number>>(new Set());

  useEffect(() => {
    // todos, inclusive os desativados: a entrega sendo editada pode usar um que saiu depois (filtrado na lista abaixo)
    api.get<Veiculo[]>("/api/veiculos").then(setVeiculos).catch((e) => setErro(e.message));
    api.get<MembroEquipe[]>("/api/equipe").then(setEquipe).catch((e) => setErro(e.message));
    api.get<ProjetoAProgramar[]>("/api/logistica/a-programar").then(async (fila) => {
      if (editando) {
        const e = await api.get<EntregaCompleta>(`/api/entregas/${id}`);
        setNumero(e.numero);
        setProjetos(e.projetos.map((p) => p.id));
        setDataEntrega(e.data);
        setPeriodo(e.periodo);
        setVeiculoId(e.veiculo_id ?? "");
        setMotoristaId(e.motorista_id ?? "");
        setAjudantes(e.ajudantes);
        setDaEntrega(new Set([e.veiculo_id, e.motorista_id, ...e.ajudantes].filter((x): x is number => !!x)));
        setEndereco({ ...ENDERECO_VAZIO, ...e.endereco });
        setContato({ nome: e.contato_nome, telefone: e.contato_telefone });
        setLevar(e.levar);
        setObservacoes(e.observacoes);
        // os projetos desta entrega também podem ser desmarcados e marcados de novo
        const daEntrega: ProjetoAProgramar[] = e.projetos.map((p) => ({
          id: p.id, numero: p.numero, status: p.status, area_m2: p.area_m2, peso_kg: 0, cliente: e.cliente, obra: e.obra,
          cidade: e.endereco.cidade, telefone: e.contato_telefone, orcamento_id: p.orcamento_id, criado_em: "",
        }));
        setDisponiveis([...daEntrega, ...fila]);
        return;
      }
      setDisponiveis(fila);
      const ids = (params.get("projetos") ?? "").split(",").map(Number).filter((n) => fila.some((p) => p.id === n));
      setProjetos(ids);
      const primeiro = fila.find((p) => p.id === ids[0]);
      if (primeiro) {
        setContato({ nome: primeiro.cliente, telefone: primeiro.telefone });
        setEndereco((e) => ({ ...e, cidade: primeiro.cidade }));
      }
    }).catch((e) => setErro(e.message));
  }, [id]);

  // prévia de carga e avisos, meio segundo depois da última mudança
  useEffect(() => {
    const meu = ++pedido.current;
    const t = setTimeout(() => {
      api.post<PreviaCarga>("/api/entregas/previa", {
        projetos, levar, data: dataEntrega || null, periodo, veiculo_id: veiculoId || null,
        motorista_id: motoristaId || null, entrega_id: id ? Number(id) : null,
      }).then((r) => meu === pedido.current && setPrevia(r)).catch((e) => meu === pedido.current && setErro(e.message));
    }, 400);
    return () => clearTimeout(t);
  }, [projetos, levar, dataEntrega, periodo, veiculoId, motoristaId, id]);

  async function buscarCep() {
    const cep = endereco.cep.replace(/\D/g, "");
    if (cep.length !== 8) {
      setErro("O CEP precisa ter 8 números.");
      return;
    }
    setBuscandoCep(true);
    setErro("");
    try {
      const r = await fetch(`https://viacep.com.br/ws/${cep}/json/`);
      const d = await r.json();
      if (d.erro) throw new Error("CEP não encontrado. Confira o número ou preencha o endereço à mão.");
      setEndereco((e) => ({ ...e, logradouro: d.logradouro || e.logradouro, bairro: d.bairro || e.bairro, cidade: d.localidade ? `${d.localidade} - ${d.uf}` : e.cidade }));
    } catch (e) {
      setErro((e as Error).message.startsWith("CEP") ? (e as Error).message : "Não deu para buscar o CEP agora. Preencha o endereço à mão.");
    } finally {
      setBuscandoCep(false);
    }
  }

  async function salvar() {
    setErro("");
    setSalvando(true);
    try {
      const corpo = {
        projetos, data: dataEntrega, periodo, veiculo_id: veiculoId || null, motorista_id: motoristaId || null,
        ajudantes, endereco, contato_nome: contato.nome, contato_telefone: contato.telefone, levar, observacoes,
      };
      const e = editando
        ? await api.put<EntregaCompleta>(`/api/entregas/${id}`, corpo)
        : await api.post<EntregaCompleta>("/api/entregas", corpo);
      navegar(`/logistica/${e.id}`);
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setSalvando(false);
    }
  }

  const veiculo = veiculos.find((v) => v.id === veiculoId);
  // ativos, mais os que esta entrega já usava (senão o select mostraria "Definir depois" e o nome sumiria)
  const veiculosLista = veiculos.filter((v) => v.ativo || (daEntrega.has(v.id) && v.id === veiculoId));
  const disponivel = (m: MembroEquipe) => m.ativo || daEntrega.has(m.id);
  const motoristas = equipe.filter((m) => m.funcao === "motorista" && disponivel(m));
  const ajudantesLista = equipe.filter((m) => m.funcao === "ajudante" && disponivel(m));
  const pct = veiculo?.capacidade_kg && previa ? Math.min(100, (previa.peso_kg / veiculo.capacidade_kg) * 100) : 0;
  const acima = !!(veiculo?.capacidade_kg && previa && previa.peso_kg > veiculo.capacidade_kg);
  const alternarProjeto = (pid: number) => setProjetos(projetos.includes(pid) ? projetos.filter((x) => x !== pid) : [...projetos, pid]);
  const end = (k: keyof Endereco) => (e: React.ChangeEvent<HTMLInputElement>) => setEndereco({ ...endereco, [k]: e.target.value });

  return (
    <>
      <header className="topo">
        <div>
          <p className="migalha"><Link to="/logistica">Logística</Link>{numero && ` / ${numeroEntrega(numero)}`}</p>
          <h1>{editando ? "Reprogramar entrega" : "Programar entrega"}</h1>
        </div>
      </header>
      {erro && <p className="erro bloco-erro">{erro}</p>}

      <div className="grade-orcamento">
        <div className="coluna-form">
          <section className="bloco">
            <h2>Projetos que vão no caminhão</h2>
            {disponiveis.length === 0 ? (
              <p className="vazio-mini">Nenhum projeto aguardando entrega.</p>
            ) : (
              <ul className="lista-ambientes">
                {disponiveis.map((p) => (
                  <li key={p.id} className={projetos.includes(p.id) ? "marcado" : ""}>
                    <label className="check">
                      <input id={`proj-${p.id}`} type="checkbox" checked={projetos.includes(p.id)} onChange={() => alternarProjeto(p.id)} />
                      <span className="num">{numeroProjeto(p.numero)}</span>
                      <span className="amb-nome">{p.cliente}<span className="sub"> · {p.obra || p.cidade}</span></span>
                      <span className={`selo projeto-${p.status}`}>{STATUS_PROJETO[p.status]}</span>
                    </label>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="bloco formulario">
            <h2>Quando e com quem</h2>
            <div className="grade-2">
              <label>Data<input id="ent-data" type="date" value={dataEntrega} onChange={(e) => setDataEntrega(e.target.value)} required /></label>
              <label>
                Período
                <select id="ent-periodo" value={periodo} onChange={(e) => setPeriodo(e.target.value as Periodo)}>
                  <option value="manha">Manhã</option>
                  <option value="tarde">Tarde</option>
                  <option value="noite">Noturna</option>
                  <option value="sabado">Sábado</option>
                </select>
              </label>
              <label>
                Veículo
                <select id="ent-veiculo" value={veiculoId} onChange={(e) => setVeiculoId(e.target.value ? Number(e.target.value) : "")}>
                  <option value="">Definir depois</option>
                  {veiculosLista.map((v) => <option key={v.id} value={v.id}>{v.nome}{v.placa && ` · ${v.placa}`}{v.capacidade_kg ? ` · ${peso(v.capacidade_kg)}` : ""}</option>)}
                </select>
              </label>
              <label>
                Motorista
                <select id="ent-motorista" value={motoristaId} onChange={(e) => setMotoristaId(e.target.value ? Number(e.target.value) : "")}>
                  <option value="">Definir depois</option>
                  {motoristas.map((m) => <option key={m.id} value={m.id}>{m.nome}</option>)}
                </select>
              </label>
            </div>
            {ajudantesLista.length > 0 && (
              <fieldset className="ajudantes">
                <legend>Ajudantes</legend>
                {ajudantesLista.map((a) => (
                  <label key={a.id} className="check">
                    <input id={`aj-${a.id}`} type="checkbox" checked={ajudantes.includes(a.id)} onChange={() => setAjudantes(ajudantes.includes(a.id) ? ajudantes.filter((x) => x !== a.id) : [...ajudantes, a.id])} />
                    {a.nome}
                  </label>
                ))}
              </fieldset>
            )}
            {veiculosLista.length === 0 && <p className="sub">Cadastre veículos, motoristas e ajudantes em <Link to="/logistica/frota">Frota & equipe</Link>.</p>}
          </section>

          <section className="bloco formulario">
            <h2>Endereço da obra</h2>
            <div className="grade-cep">
              <label>CEP<input id="ent-cep" inputMode="numeric" value={endereco.cep} onChange={end("cep")} placeholder="00000-000" /></label>
              <button type="button" onClick={buscarCep} disabled={buscandoCep}>{buscandoCep ? "Buscando…" : "Buscar CEP"}</button>
            </div>
            <div className="grade-endereco">
              <label className="largo-2">Rua / avenida<input id="ent-rua" value={endereco.logradouro} onChange={end("logradouro")} /></label>
              <label>Número<input id="ent-num" value={endereco.numero} onChange={end("numero")} /></label>
              <label>Bairro<input id="ent-bairro" value={endereco.bairro} onChange={end("bairro")} /></label>
              <label className="largo-2">Cidade<input id="ent-cidade" value={endereco.cidade} onChange={end("cidade")} /></label>
              <label className="largo-3">Complemento / referência<input id="ent-comp" value={endereco.complemento} onChange={end("complemento")} placeholder="Ex.: portão azul, descarregar pela lateral" /></label>
              <label>Recebe na obra<input id="ent-contato" value={contato.nome} onChange={(e) => setContato({ ...contato, nome: e.target.value })} /></label>
              <label className="largo-2">Telefone<input id="ent-tel" value={contato.telefone} onChange={(e) => setContato({ ...contato, telefone: e.target.value })} /></label>
            </div>
            <label>Observações para o motorista<textarea id="ent-obs" rows={2} value={observacoes} onChange={(e) => setObservacoes(e.target.value)} placeholder="Ex.: rua estreita, caminhão grande não entra; ligar 30 min antes" /></label>
          </section>
        </div>

        <aside className="bloco painel-lateral carga">
          <h2>Carga</h2>
          <label className="check"><input id="lev-blocos" type="checkbox" checked={levar.blocos} onChange={(e) => setLevar({ ...levar, blocos: e.target.checked })} /> Levar blocos de enchimento</label>
          <label className="check"><input id="lev-tela" type="checkbox" checked={levar.tela} onChange={(e) => setLevar({ ...levar, tela: e.target.checked })} /> Levar tela soldada</label>
          <label className="check"><input id="lev-escoras" type="checkbox" checked={levar.escoras} onChange={(e) => setLevar({ ...levar, escoras: e.target.checked })} /> Levar escoras</label>
          {previa && (
            <>
              <dl className="totais">
                <div><dt>Área</dt><dd className="num">{num(previa.area_m2)} m²</dd></div>
                <div><dt>Itens</dt><dd className="num">{previa.itens.length}</dd></div>
                <div className="total"><dt>Peso</dt><dd className="num">{peso(previa.peso_kg)}</dd></div>
              </dl>
              {veiculo?.capacidade_kg ? (
                <div className="capacidade" title={`${Math.round(pct)}% da capacidade`}>
                  <div className="capacidade-trilho"><span className={acima ? "acima" : ""} style={{ width: `${pct}%` }} /></div>
                  <span className="sub">{acima ? "Acima da capacidade" : `${Math.round(pct)}% de ${peso(veiculo.capacidade_kg)}`}</span>
                </div>
              ) : null}
              {previa.avisos.map((a) => <p key={a} className="aviso">{a}</p>)}
            </>
          )}
          <button className="primario largo-botao" disabled={projetos.length === 0 || !dataEntrega || salvando} onClick={salvar}>
            {salvando ? "Salvando…" : editando ? "Salvar alterações" : "Programar entrega"}
          </button>
        </aside>
      </div>
    </>
  );
}
