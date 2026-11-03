import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { CampoCliente } from "../components/CampoCliente";
import { CondicoesOrcamento } from "../components/CondicoesOrcamento";
import { TipoOrcamento } from "../components/TipoOrcamento";
import { PlantaSVG, type EstiloAmbiente } from "../components/PlantaSVG";
import { api } from "../lib/api";
import { corSistema, num, numeroOrcamento } from "../lib/formato";
import { atualizarPrecos, montarItens, precosMudaram, sistemasParaEditar } from "../lib/orcamento";
import type {
  ClienteDoOrcamento, Configuracao, DadosOrcamento, Direcao, OpcoesOrcamento, OrcamentoCompleto, Paginacao, Planta, Sistema,
} from "../lib/tipos";

const ETAPAS = ["Cliente", "Projeto", "Lajes", "Paginação", "Orçamento"];

interface Escolha {
  sistema_id: number;
  direcao: Direcao;
}

/** Orçamento pela planta (DWG/DXF). Com `existente`, reabre um orçamento salvo com a planta e as escolhas dele. */
export function NovoOrcamento({ existente }: { existente?: OrcamentoCompleto }) {
  const navegar = useNavigate();
  const [params] = useSearchParams();
  const [etapa, setEtapa] = useState(0);
  const [sistemas, setSistemas] = useState<Sistema[]>([]);
  const [config, setConfig] = useState<Configuracao | null>(null);

  const [cliente, setCliente] = useState<ClienteDoOrcamento>({ cliente: "", obra: "", cidade: "", telefone: "" });
  const [planta, setPlanta] = useState<Planta | null>(null);
  const [escolhas, setEscolhas] = useState<Record<string, Escolha>>({});
  const [sistemaPadrao, setSistemaPadrao] = useState<number>(0);
  const [paginacao, setPaginacao] = useState<Paginacao | null>(null);
  const [opcoes, setOpcoes] = useState<OpcoesOrcamento>({
    incluir_concreto: false, incluir_tela: true, incluir_escoras: true, distancia_km: 0, margem_pct: 0, desconto_pct: 0,
  });

  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState("");
  const [atuais, setAtuais] = useState<{ config: Configuracao; sistemas: Sistema[] } | null>(null);

  useEffect(() => {
    Promise.all([api.get<Sistema[]>("/api/sistemas"), api.get<Configuracao>("/api/configuracao")]).then(([s, c]) => {
      const ativos = s.filter((x) => x.ativo);
      setAtuais({ config: c, sistemas: ativos });
      setSistemaPadrao(ativos.find((x) => x.altura_cm === 16)?.id ?? ativos[0]?.id ?? 0);
      if (existente && existente.dados.planta) {
        const d = existente.dados;
        setCliente({ cliente: existente.cliente, obra: existente.obra, cidade: existente.cidade, telefone: existente.telefone,
          cliente_id: existente.cliente_id });
        setSistemas(sistemasParaEditar(d.sistemas, ativos));
        setConfig(d.config);
        setOpcoes(d.opcoes);
        setPlanta(d.planta);
        setEscolhas(Object.fromEntries(d.paginacao.paineis.map((p) => [p.id, { sistema_id: p.sistema_id, direcao: p.direcao }])));
        setPaginacao(d.paginacao);
        setEtapa(4);
        return;
      }
      setSistemas(ativos);
      setConfig(c);
      setOpcoes((o) => ({ ...o, margem_pct: c.comercial.margem_padrao }));
    }).catch((e) => setErro(`Não foi possível carregar os sistemas e preços: ${e.message}`));
  }, [existente]);

  const mudouPreco = !!existente && !!atuais && !!config && precosMudaram(config, sistemas, atuais.config, atuais.sistemas);
  // a paginação só vale se foi feita com as lajes e escolhas de agora (ao editar, mudar a seleção pede paginar de novo)
  const paginacaoValida = !!paginacao && paginacao.paineis.length === Object.keys(escolhas).length
    && paginacao.paineis.every((p) => escolhas[p.id]?.sistema_id === p.sistema_id && escolhas[p.id]?.direcao === p.direcao);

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
      if (!cliente.cliente.trim()) {
        setEtapa(0);
        throw new Error("Informe o nome do cliente.");
      }
      const dados: DadosOrcamento = {
        tipo: "planta",
        planta: planta!, paginacao: paginacao!, sistemas, opcoes, itens: calculo!.itens, subtotal: calculo!.subtotal,
        config: config!,
      };
      const corpo = { ...cliente, status: existente?.status ?? "rascunho", area_m2: calculo!.area, total: calculo!.total, dados };
      const o = existente
        ? await api.put<OrcamentoCompleto>(`/api/orcamentos/${existente.id}`, corpo)
        : await api.post<OrcamentoCompleto>("/api/orcamentos", corpo);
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
          {existente && <p className="migalha">Orçamentos / {numeroOrcamento(existente.numero)}</p>}
          <h1>{existente ? `Editar orçamento ${numeroOrcamento(existente.numero)}` : "Orçamento pela planta"}</h1>
          <p className="sub">{cliente.cliente ? `${cliente.cliente}${cliente.obra ? ` · ${cliente.obra}` : ""}` : "Preencha os dados e envie o projeto"}</p>
        </div>
        {!existente && <TipoOrcamento />}
      </header>
      {mudouPreco && (
        <div className="aviso linha-aviso">
          <span>Os preços da fábrica mudaram desde este orçamento. Ele continua com os preços de quando foi feito.</span>
          <button type="button" className="pequeno" onClick={() => {
            setConfig(atuais!.config);
            setSistemas(atualizarPrecos(sistemas, atuais!.sistemas));
          }}>Usar preços atuais</button>
        </div>
      )}

      <ol className="etapas">
        {ETAPAS.map((e, i) => (
          <li key={e} className={i === etapa ? "atual" : i < etapa ? "feita" : ""}>
            <button type="button" disabled={i > etapa && !(existente && (i <= 2 || paginacaoValida))} onClick={() => setEtapa(i)}>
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
              <CampoCliente id="cli-nome" valor={cliente} aoMudar={setCliente} />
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

      {etapa === 4 && calculo && <CondicoesOrcamento opcoes={opcoes} setOpcoes={setOpcoes} calculo={calculo} catalogo={config?.adicionais ?? []} />}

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
          <button type="button" className="primario" disabled={ocupado || !paginacaoValida} onClick={salvar}>
            {ocupado ? "Salvando…" : existente ? "Salvar alterações" : "Salvar orçamento"}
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
            <strong>{ocupado ? "Lendo o projeto…" : "Arraste a planta aqui (DWG ou DXF)"}</strong>
            <span>ou clique para escolher. DWG (AutoCAD R14 ao 2018) ou DXF.</span>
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
                  <span className="num">{num(a.area_m2)} m²</span>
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
          <strong className="num">{num(area)} m²</strong>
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
                <td className="dir num">{p.resultado.quantitativos.vigotas_un}</td>
                <td className="dir num">{num(p.resultado.vao_maximo_m)} m</td>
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
                <td className="dir num">{num(l.comprimento_m)} m</td>
                <td className="dir num">{l.quantidade}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
