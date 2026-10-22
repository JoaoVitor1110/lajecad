import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { PlantaSVG, type EstiloAmbiente } from "../components/PlantaSVG";
import { api } from "../lib/api";
import { brl, corSistema, num } from "../lib/formato";
import { montarItens } from "../lib/orcamento";
import type {
  Configuracao, DadosOrcamento, Direcao, OpcoesOrcamento, OrcamentoCompleto, Paginacao, Planta, Sistema,
} from "../lib/tipos";

const ETAPAS = ["Cliente", "Projeto", "Lajes", "Paginação", "Orçamento"];

interface Escolha {
  sistema_id: number;
  direcao: Direcao;
}

export function NovoOrcamento() {
  const navegar = useNavigate();
  const [params] = useSearchParams();
  const [etapa, setEtapa] = useState(0);
  const [sistemas, setSistemas] = useState<Sistema[]>([]);
  const [config, setConfig] = useState<Configuracao | null>(null);

  const [cliente, setCliente] = useState({ cliente: "", obra: "", cidade: "", telefone: "" });
  const [planta, setPlanta] = useState<Planta | null>(null);
  const [escolhas, setEscolhas] = useState<Record<string, Escolha>>({});
  const [sistemaPadrao, setSistemaPadrao] = useState<number>(0);
  const [paginacao, setPaginacao] = useState<Paginacao | null>(null);
  const [opcoes, setOpcoes] = useState<OpcoesOrcamento>({
    incluir_concreto: false, incluir_tela: true, incluir_escoras: true, distancia_km: 0, margem_pct: 0, desconto_pct: 0,
  });

  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");

  useEffect(() => {
    api.get<Sistema[]>("/api/sistemas").then((s) => {
      const ativos = s.filter((x) => x.ativo);
      setSistemas(ativos);
      setSistemaPadrao(ativos.find((x) => x.altura_cm === 16)?.id ?? ativos[0]?.id ?? 0);
    });
    api.get<Configuracao>("/api/configuracao").then((c) => {
      setConfig(c);
      setOpcoes((o) => ({ ...o, margem_pct: c.comercial.margem_padrao }));
    });
  }, []);

  async function executar(acao: () => Promise<void>) {
    setErro("");
    setOcupado(true);
    try {
      await acao();
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setOcupado(false);
    }
  }

  const carregarPlanta = (p: Planta) => {
    setPlanta(p);
    setEscolhas({});
    setPaginacao(null);
  };

  const enviarArquivo = (arquivo: File, unidade: string) =>
    executar(async () => {
      const fd = new FormData();
      fd.append("arquivo", arquivo);
      fd.append("unidade", unidade);
      carregarPlanta(await api.post<Planta>("/api/projeto/importar", fd));
    });

  const usarExemplo = () => executar(async () => carregarPlanta(await api.get<Planta>("/api/projeto/exemplo")));

  // atalho "Planta de exemplo" do painel: já abre na escolha das lajes
  useEffect(() => {
    if (params.get("exemplo") !== "1") return;
    setCliente({ cliente: "Cliente de exemplo", obra: "Casa térrea 12 × 9 m", cidade: "", telefone: "" });
    executar(async () => {
      carregarPlanta(await api.get<Planta>("/api/projeto/exemplo"));
      setEtapa(2);
    });
  }, []);

  const paginar = () =>
    executar(async () => {
      const paineis = planta!.ambientes
        .filter((a) => escolhas[a.id])
        .map((a) => ({ id: a.id, nome: a.nome, pontos: a.pontos, ...escolhas[a.id] }));
      setPaginacao(await api.post<Paginacao>("/api/projeto/paginar", { paineis }));
      setEtapa(3);
    });

  const calculo = useMemo(
    () => (paginacao && config ? montarItens(paginacao, sistemas, config, opcoes) : null),
    [paginacao, sistemas, config, opcoes],
  );

  const salvar = () =>
    executar(async () => {
      const dados: DadosOrcamento = {
        planta: planta!, paginacao: paginacao!, sistemas, opcoes, itens: calculo!.itens, subtotal: calculo!.subtotal,
        config: config!,
      };
      const o = await api.post<OrcamentoCompleto>("/api/orcamentos", {
        ...cliente, status: "rascunho", area_m2: calculo!.area, total: calculo!.total, dados,
      });
      navegar(`/orcamentos/${o.id}`);
    });

  const selecionados = Object.keys(escolhas).length;
  const podeAvancar = [
    cliente.cliente.trim().length > 0,
    !!planta && planta.ambientes.length > 0,
    selecionados > 0,
    !!paginacao,
    true,
  ][etapa];

  return (
    <>
      <header className="topo">
        <div>
          <h1>Novo orçamento</h1>
          <p className="sub">{cliente.cliente ? `${cliente.cliente}${cliente.obra ? ` · ${cliente.obra}` : ""}` : "Preencha os dados e envie o projeto"}</p>
        </div>
      </header>

      <ol className="etapas">
        {ETAPAS.map((e, i) => (
          <li key={e} className={i === etapa ? "atual" : i < etapa ? "feita" : ""}>
            <button type="button" disabled={i > etapa} onClick={() => setEtapa(i)}>
              <span className="etapa-num">{i + 1}</span>
              {e}
            </button>
          </li>
        ))}
      </ol>

      {erro && <p className="erro bloco-erro">{erro}</p>}

      {etapa === 0 && (
        <section className="bloco formulario">
          <h2>Dados do cliente</h2>
          <div className="grade-2">
            <label>
              Cliente *
              <input id="cli-nome" value={cliente.cliente} onChange={(e) => setCliente({ ...cliente, cliente: e.target.value })} placeholder="Nome ou empresa" />
            </label>
            <label>
              Telefone / WhatsApp
              <input id="cli-tel" value={cliente.telefone} onChange={(e) => setCliente({ ...cliente, telefone: e.target.value })} placeholder="(00) 00000-0000" />
            </label>
            <label>
              Obra
              <input id="cli-obra" value={cliente.obra} onChange={(e) => setCliente({ ...cliente, obra: e.target.value })} placeholder="Ex.: Residência Silva" />
            </label>
            <label>
              Cidade
              <input id="cli-cidade" value={cliente.cidade} onChange={(e) => setCliente({ ...cliente, cidade: e.target.value })} placeholder="Cidade - UF" />
            </label>
          </div>
        </section>
      )}

      {etapa === 1 && (
        <EtapaProjeto planta={planta} ocupado={ocupado} aoEnviar={enviarArquivo} aoUsarExemplo={usarExemplo} />
      )}

      {etapa === 2 && planta && (
        <EtapaLajes
          planta={planta}
          sistemas={sistemas}
          escolhas={escolhas}
          setEscolhas={setEscolhas}
          sistemaPadrao={sistemaPadrao}
          setSistemaPadrao={setSistemaPadrao}
        />
      )}

      {etapa === 3 && planta && paginacao && <EtapaPaginacao planta={planta} paginacao={paginacao} sistemas={sistemas} />}

      {etapa === 4 && calculo && (
        <EtapaOrcamento opcoes={opcoes} setOpcoes={setOpcoes} calculo={calculo} />
      )}

      <footer className="rodape-acoes">
        <button type="button" disabled={etapa === 0 || ocupado} onClick={() => setEtapa(etapa - 1)}>Voltar</button>
        {etapa < 2 && (
          <button type="button" className="primario" disabled={!podeAvancar || ocupado} onClick={() => setEtapa(etapa + 1)}>
            Continuar
          </button>
        )}
        {etapa === 2 && (
          <button type="button" className="primario" disabled={!podeAvancar || ocupado} onClick={paginar}>
            {ocupado ? "Paginando…" : `Paginar ${selecionados} laje${selecionados === 1 ? "" : "s"}`}
          </button>
        )}
        {etapa === 3 && (
          <button type="button" className="primario" onClick={() => setEtapa(4)}>Ver orçamento</button>
        )}
        {etapa === 4 && (
          <button type="button" className="primario" disabled={ocupado} onClick={salvar}>
            {ocupado ? "Salvando…" : "Salvar orçamento"}
          </button>
        )}
      </footer>
    </>
  );
}

function EtapaProjeto({ planta, ocupado, aoEnviar, aoUsarExemplo }: {
  planta: Planta | null;
  ocupado: boolean;
  aoEnviar: (f: File, unidade: string) => void;
  aoUsarExemplo: () => void;
}) {
  const [unidade, setUnidade] = useState("auto");
  const [arrastando, setArrastando] = useState(false);

  return (
    <section className="bloco">
      <h2>Projeto arquitetônico</h2>
      <div className="grade-projeto">
        <div>
          <label
            className={`soltar${arrastando ? " ativo" : ""}`}
            onDragOver={(e) => {
              e.preventDefault();
              setArrastando(true);
            }}
            onDragLeave={() => setArrastando(false)}
            onDrop={(e) => {
              e.preventDefault();
              setArrastando(false);
              const f = e.dataTransfer.files[0];
              if (f) aoEnviar(f, unidade);
            }}
          >
            <input
              id="arquivo-dxf"
              type="file"
              accept=".dxf,.dwg"
              hidden
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) aoEnviar(f, unidade);
                e.target.value = "";
              }}
            />
            <strong>{ocupado ? "Lendo o projeto…" : "Arraste o arquivo DXF aqui"}</strong>
            <span>ou clique para escolher. Recebeu DWG? No AutoCAD, use Salvar como › DXF.</span>
          </label>
          <div className="linha-opcoes">
            <label className="inline">
              Unidade do desenho
              <select id="unidade" value={unidade} onChange={(e) => setUnidade(e.target.value)}>
                <option value="auto">Detectar</option>
                <option value="mm">Milímetros</option>
                <option value="cm">Centímetros</option>
                <option value="m">Metros</option>
              </select>
            </label>
            <button type="button" onClick={aoUsarExemplo} disabled={ocupado}>Usar planta de exemplo</button>
          </div>
        </div>
        <div className="resumo-projeto">
          {planta ? (
            <>
              <PlantaSVG planta={planta} altura={300} interativo={false} />
              <p>
                <strong>{planta.ambientes.length}</strong> ambientes encontrados · desenho de{" "}
                {num(planta.limites[2], 1)} × {num(planta.limites[3], 1)} m
              </p>
              {planta.avisos.map((a) => <p key={a} className="aviso">{a}</p>)}
            </>
          ) : (
            <p className="vazio">A planta aparece aqui depois do envio.</p>
          )}
        </div>
      </div>
    </section>
  );
}

function EtapaLajes({ planta, sistemas, escolhas, setEscolhas, sistemaPadrao, setSistemaPadrao }: {
  planta: Planta;
  sistemas: Sistema[];
  escolhas: Record<string, Escolha>;
  setEscolhas: (e: Record<string, Escolha>) => void;
  sistemaPadrao: number;
  setSistemaPadrao: (id: number) => void;
}) {
  const alternar = (id: string) => {
    const novo = { ...escolhas };
    if (novo[id]) delete novo[id];
    else novo[id] = { sistema_id: sistemaPadrao, direcao: "auto" };
    setEscolhas(novo);
  };
  const todos = () =>
    setEscolhas(Object.fromEntries(planta.ambientes.map((a) => [a.id, escolhas[a.id] ?? { sistema_id: sistemaPadrao, direcao: "auto" as Direcao }])));

  const estilos: Record<string, EstiloAmbiente> = {};
  for (const a of planta.ambientes) {
    const e = escolhas[a.id];
    if (e) estilos[a.id] = { cor: corSistema(e.sistema_id), selecionado: true, rotulo: sistemas.find((s) => s.id === e.sistema_id)?.nome };
  }
  const area = planta.ambientes.filter((a) => escolhas[a.id]).reduce((s, a) => s + a.area_m2, 0);

  return (
    <section className="grade-planta">
      <div className="bloco">
        <PlantaSVG planta={planta} estilos={estilos} aoClicarAmbiente={(a) => alternar(a.id)} />
      </div>
      <div className="bloco painel-lateral">
        <h2>Lajes</h2>
        <p className="sub">Clique nos ambientes da planta ou marque na lista.</p>
        <div className="linha-opcoes">
          <label className="inline">
            Sistema padrão
            <select id="sistema-padrao" value={sistemaPadrao} onChange={(e) => setSistemaPadrao(Number(e.target.value))}>
              {sistemas.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}
            </select>
          </label>
          <button type="button" onClick={todos}>Marcar todos</button>
        </div>
        <ul className="lista-ambientes">
          {planta.ambientes.map((a) => {
            const e = escolhas[a.id];
            return (
              <li key={a.id} className={e ? "marcado" : ""}>
                <label className="check">
                  <input id={`amb-${a.id}`} type="checkbox" checked={!!e} onChange={() => alternar(a.id)} />
                  <span className="amb-cor" style={{ background: e ? corSistema(e.sistema_id) : "transparent" }} />
                  <span className="amb-nome">{a.nome}</span>
                  <span className="mono">{num(a.area_m2)} m²</span>
                </label>
                {e && (
                  <div className="amb-config">
                    <select
                      id={`sis-${a.id}`}
                      aria-label={`Sistema de laje de ${a.nome}`}
                      value={e.sistema_id}
                      onChange={(ev) => setEscolhas({ ...escolhas, [a.id]: { ...e, sistema_id: Number(ev.target.value) } })}
                    >
                      {sistemas.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}
                    </select>
                    <select
                      id={`dir-${a.id}`}
                      aria-label={`Direção das vigotas de ${a.nome}`}
                      value={e.direcao}
                      onChange={(ev) => setEscolhas({ ...escolhas, [a.id]: { ...e, direcao: ev.target.value as Direcao } })}
                    >
                      <option value="auto">Menor vão</option>
                      <option value="x">Horizontal</option>
                      <option value="y">Vertical</option>
                    </select>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
        <p className="total-linha">
          <span>{Object.keys(escolhas).length} lajes</span>
          <strong className="mono">{num(area)} m²</strong>
        </p>
      </div>
    </section>
  );
}

function EtapaPaginacao({ planta, paginacao, sistemas }: { planta: Planta; paginacao: Paginacao; sistemas: Sistema[] }) {
  const estilos: Record<string, EstiloAmbiente> = {};
  for (const p of paginacao.paineis) {
    estilos[p.id] = { cor: corSistema(p.sistema_id), rotulo: `${p.resultado.quantitativos.vigotas_un} vigotas · vão ${num(p.resultado.vao_maximo_m)} m` };
  }
  const grupos = paginacao.paineis.map((p) => ({ cor: corSistema(p.sistema_id), lista: p.resultado.vigotas }));
  const nomeSistema = (id: number) => sistemas.find((s) => s.id === id)?.nome ?? `Sistema ${id}`;
  const avisos = paginacao.paineis.flatMap((p) => p.resultado.avisos.map((a) => `${p.nome}: ${a}`));

  return (
    <section className="grade-planta">
      <div className="bloco">
        <PlantaSVG planta={planta} estilos={estilos} vigotas={grupos} />
      </div>
      <div className="bloco painel-lateral">
        <h2>Paginação</h2>
        {avisos.length > 0 && (
          <div className="avisos">
            {avisos.map((a) => <p key={a} className="aviso">{a}</p>)}
          </div>
        )}
        <h3>Por ambiente</h3>
        <table className="tabela compacta">
          <thead>
            <tr><th>Ambiente</th><th className="dir">Vigotas</th><th className="dir">Vão</th></tr>
          </thead>
          <tbody>
            {paginacao.paineis.map((p) => (
              <tr key={p.id}>
                <td><span className="amb-cor" style={{ background: corSistema(p.sistema_id) }} /> {p.nome}</td>
                <td className="dir mono">{p.resultado.quantitativos.vigotas_un}</td>
                <td className="dir mono">{num(p.resultado.vao_maximo_m)} m</td>
              </tr>
            ))}
          </tbody>
        </table>
        <h3>Tabela de produção</h3>
        <table className="tabela compacta">
          <thead>
            <tr><th>Sistema</th><th className="dir">Comprimento</th><th className="dir">Qtd.</th></tr>
          </thead>
          <tbody>
            {paginacao.producao.map((l) => (
              <tr key={`${l.sistema_id}-${l.comprimento_m}`}>
                <td>{nomeSistema(l.sistema_id)}</td>
                <td className="dir mono">{num(l.comprimento_m)} m</td>
                <td className="dir mono">{l.quantidade}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function EtapaOrcamento({ opcoes, setOpcoes, calculo }: {
  opcoes: OpcoesOrcamento;
  setOpcoes: (o: OpcoesOrcamento) => void;
  calculo: ReturnType<typeof montarItens>;
}) {
  const numero = (campo: keyof OpcoesOrcamento) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setOpcoes({ ...opcoes, [campo]: Math.max(0, Number(e.target.value) || 0) });
  const marcar = (campo: keyof OpcoesOrcamento) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setOpcoes({ ...opcoes, [campo]: e.target.checked });

  return (
    <section className="grade-orcamento">
      <div className="bloco">
        <h2>Itens</h2>
        <div className="tabela-rolagem">
          <table className="tabela">
            <thead>
              <tr><th>Descrição</th><th className="dir">Qtd.</th><th>Un.</th><th className="dir">Preço</th><th className="dir">Total</th></tr>
            </thead>
            <tbody>
              {calculo.itens.map((i) => (
                <tr key={i.descricao}>
                  <td>{i.descricao}</td>
                  <td className="dir mono">{num(i.quantidade)}</td>
                  <td>{i.unidade}</td>
                  <td className="dir mono">{brl(i.preco)}</td>
                  <td className="dir mono">{brl(i.total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="bloco painel-lateral">
        <h2>Condições</h2>
        <label className="check"><input id="op-concreto" type="checkbox" checked={opcoes.incluir_concreto} onChange={marcar("incluir_concreto")} /> Incluir concreto da capa</label>
        <label className="check"><input id="op-tela" type="checkbox" checked={opcoes.incluir_tela} onChange={marcar("incluir_tela")} /> Incluir tela soldada</label>
        <label className="check"><input id="op-escoras" type="checkbox" checked={opcoes.incluir_escoras} onChange={marcar("incluir_escoras")} /> Incluir locação de escoras</label>
        <div className="grade-3">
          <label>Distância (km)<input id="op-km" type="number" min={0} value={opcoes.distancia_km} onChange={numero("distancia_km")} /></label>
          <label>Margem (%)<input id="op-margem" type="number" min={0} value={opcoes.margem_pct} onChange={numero("margem_pct")} /></label>
          <label>Desconto (%)<input id="op-desc" type="number" min={0} max={100} value={opcoes.desconto_pct} onChange={numero("desconto_pct")} /></label>
        </div>
        <dl className="totais">
          <div><dt>Subtotal</dt><dd className="mono">{brl(calculo.subtotal)}</dd></div>
          <div><dt>Área</dt><dd className="mono">{num(calculo.area)} m²</dd></div>
          <div><dt>Preço por m²</dt><dd className="mono">{brl(calculo.area ? calculo.total / calculo.area : 0)}</dd></div>
          <div className="total"><dt>Total</dt><dd className="mono">{brl(calculo.total)}</dd></div>
        </dl>
      </div>
    </section>
  );
}
