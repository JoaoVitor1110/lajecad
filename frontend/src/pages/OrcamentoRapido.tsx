import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CondicoesOrcamento } from "../components/CondicoesOrcamento";
import { TipoOrcamento } from "../components/TipoOrcamento";
import { api } from "../lib/api";
import { num } from "../lib/formato";
import { montarItens } from "../lib/orcamento";
import type { Comodo, Configuracao, DadosOrcamento, OpcoesOrcamento, OrcamentoCompleto, Paginacao, Sistema } from "../lib/tipos";

interface Linha {
  id: string;
  nome: string;
  vao: string;
  largura: string;
  sistema_id: number;
}

let sequencia = 0;
const novaLinha = (sistema_id: number, nome = ""): Linha => ({ id: `C${++sequencia}`, nome, vao: "", largura: "", sistema_id });
const numero = (v: string) => Number(v.replace(",", "."));

/** Orçamento sem planta: o cliente informa os cômodos (vão × largura) e o sistema calcula tudo pela tabela da fábrica. */
export function OrcamentoRapido() {
  const navegar = useNavigate();
  const [sistemas, setSistemas] = useState<Sistema[]>([]);
  const [config, setConfig] = useState<Configuracao | null>(null);
  const [cliente, setCliente] = useState({ cliente: "", obra: "", cidade: "", telefone: "" });
  const [linhas, setLinhas] = useState<Linha[]>([]);
  const [paginacao, setPaginacao] = useState<Paginacao | null>(null);
  const [calculando, setCalculando] = useState(false);
  const [opcoes, setOpcoes] = useState<OpcoesOrcamento>({
    incluir_concreto: false, incluir_tela: true, incluir_escoras: true, distancia_km: 0, margem_pct: 0, desconto_pct: 0,
  });
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);
  const pedido = useRef(0);

  useEffect(() => {
    api.get<Sistema[]>("/api/sistemas").then((s) => {
      const ativos = s.filter((x) => x.ativo);
      setSistemas(ativos);
      const padrao = ativos.find((x) => x.altura_cm === 16)?.id ?? ativos[0]?.id ?? 0;
      setLinhas([novaLinha(padrao, "Sala"), novaLinha(padrao, "Cozinha"), novaLinha(padrao, "Quarto")]);
    });
    api.get<Configuracao>("/api/configuracao").then((c) => {
      setConfig(c);
      setOpcoes((o) => ({ ...o, margem_pct: c.comercial.margem_padrao }));
    });
  }, []);

  const validas = linhas.filter((l) => numero(l.vao) > 0.3 && numero(l.largura) > 0.3);

  // recalcula sozinho meio segundo depois da última alteração
  useEffect(() => {
    if (validas.length === 0) {
      setPaginacao(null);
      return;
    }
    const meu = ++pedido.current;
    const t = setTimeout(async () => {
      setCalculando(true);
      try {
        const paineis = validas.map((l) => {
          const vao = numero(l.vao);
          const larg = numero(l.largura);
          return {
            id: l.id, nome: l.nome.trim() || "Laje", sistema_id: l.sistema_id, direcao: "y",
            pontos: [[0, 0], [larg, 0], [larg, vao], [0, vao]],
          };
        });
        const r = await api.post<Paginacao>("/api/projeto/paginar", { paineis });
        if (meu === pedido.current) {
          setPaginacao(r);
          setErro("");
        }
      } catch (e) {
        if (meu === pedido.current) setErro((e as Error).message);
      } finally {
        if (meu === pedido.current) setCalculando(false);
      }
    }, 500);
    return () => clearTimeout(t);
  }, [JSON.stringify(validas)]);

  const calculo = useMemo(
    () => (paginacao && config ? montarItens(paginacao, sistemas, config, opcoes) : null),
    [paginacao, sistemas, config, opcoes],
  );

  const mudar = (id: string, campo: keyof Linha, valor: string | number) =>
    setLinhas(linhas.map((l) => (l.id === id ? { ...l, [campo]: valor } : l)));

  const porId = (id: string) => paginacao?.paineis.find((p) => p.id === id);
  const avisos = paginacao?.paineis.flatMap((p) => p.resultado.avisos.map((a) => `${p.nome}: ${a}`)) ?? [];
  const desatualizado = calculando || !paginacao || paginacao.paineis.length !== validas.length;

  async function salvar() {
    if (!cliente.cliente.trim()) {
      setErro("Informe o nome do cliente.");
      return;
    }
    setSalvando(true);
    setErro("");
    try {
      const comodos: Comodo[] = validas.map((l) => ({
        id: l.id, nome: l.nome.trim() || "Laje", vao_m: numero(l.vao), largura_m: numero(l.largura), sistema_id: l.sistema_id,
      }));
      const dados: DadosOrcamento = {
        tipo: "rapido", planta: null, comodos, paginacao: paginacao!, sistemas, opcoes,
        itens: calculo!.itens, subtotal: calculo!.subtotal, config: config!,
      };
      const o = await api.post<OrcamentoCompleto>("/api/orcamentos", {
        ...cliente, status: "rascunho", area_m2: calculo!.area, total: calculo!.total, dados,
      });
      navegar(`/orcamentos/${o.id}`);
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setSalvando(false);
    }
  }

  return (
    <>
      <header className="topo">
        <div>
          <h1>Orçamento rápido</h1>
          <p className="sub">Sem planta: informe os cômodos e o preço sai na hora. O projeto pode ser emitido depois da aprovação.</p>
        </div>
        <TipoOrcamento />
      </header>

      {erro && <p className="erro bloco-erro">{erro}</p>}

      <section className="bloco formulario">
        <h2>Cliente</h2>
        <div className="grade-2">
          <label>Cliente *<input id="r-cliente" value={cliente.cliente} onChange={(e) => setCliente({ ...cliente, cliente: e.target.value })} placeholder="Nome ou empresa" /></label>
          <label>Telefone / WhatsApp<input id="r-tel" value={cliente.telefone} onChange={(e) => setCliente({ ...cliente, telefone: e.target.value })} placeholder="(00) 00000-0000" /></label>
          <label>Obra<input id="r-obra" value={cliente.obra} onChange={(e) => setCliente({ ...cliente, obra: e.target.value })} placeholder="Ex.: Sobrado Silva" /></label>
          <label>Cidade<input id="r-cidade" value={cliente.cidade} onChange={(e) => setCliente({ ...cliente, cidade: e.target.value })} placeholder="Cidade - UF" /></label>
        </div>
      </section>

      <section className="bloco">
        <div className="filtros">
          <div>
            <h2>Cômodos</h2>
            <p className="sub">O vão é o lado por onde as vigotas atravessam (normalmente o menor). Só tem a área? Use uma linha com o vão típico e largura = área ÷ vão.</p>
          </div>
        </div>
        <div className="tabela-rolagem">
          <table className="tabela editavel tabela-comodos">
            <thead>
              <tr><th>Cômodo</th><th>Vão (m)</th><th>Largura (m)</th><th>Sistema</th><th className="dir">Área</th><th className="dir">Vigotas</th><th /></tr>
            </thead>
            <tbody>
              {linhas.map((l) => {
                const p = porId(l.id);
                const area = numero(l.vao) * numero(l.largura);
                return (
                  <tr key={l.id}>
                    <td><input id={`nome-${l.id}`} aria-label="Nome do cômodo" value={l.nome} onChange={(e) => mudar(l.id, "nome", e.target.value)} /></td>
                    <td><input id={`vao-${l.id}`} aria-label={`Vão de ${l.nome}`} inputMode="decimal" className="num" value={l.vao} onChange={(e) => mudar(l.id, "vao", e.target.value)} placeholder="3,50" /></td>
                    <td><input id={`larg-${l.id}`} aria-label={`Largura de ${l.nome}`} inputMode="decimal" className="num" value={l.largura} onChange={(e) => mudar(l.id, "largura", e.target.value)} placeholder="4,00" /></td>
                    <td>
                      <select id={`sis-${l.id}`} aria-label={`Sistema de ${l.nome}`} value={l.sistema_id} onChange={(e) => mudar(l.id, "sistema_id", Number(e.target.value))}>
                        {sistemas.map((s) => <option key={s.id} value={s.id}>{s.nome}</option>)}
                      </select>
                    </td>
                    <td className="dir num">{area > 0 ? `${num(area)} m²` : "—"}</td>
                    <td className="dir num">{p ? `${p.resultado.quantitativos.vigotas_un} × ${num(p.resultado.vigotas[0]?.comprimento_m ?? 0)} m` : "—"}</td>
                    <td><button type="button" className="pequeno perigo" onClick={() => setLinhas(linhas.filter((x) => x.id !== l.id))} aria-label={`Remover ${l.nome}`}>Remover</button></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="linha-opcoes">
          <button type="button" onClick={() => setLinhas([...linhas, novaLinha(linhas[linhas.length - 1]?.sistema_id ?? sistemas[0]?.id ?? 0)])}>
            Adicionar cômodo
          </button>
          <span className="sub">{calculando ? "Calculando…" : validas.length ? `${validas.length} cômodo${validas.length === 1 ? "" : "s"} · ${num(calculo?.area ?? 0)} m²` : "Preencha vão e largura"}</span>
        </div>
        {avisos.length > 0 && <div className="avisos">{avisos.map((a) => <p key={a} className="aviso">{a}</p>)}</div>}
      </section>

      {calculo && <CondicoesOrcamento opcoes={opcoes} setOpcoes={setOpcoes} calculo={calculo} />}

      <footer className="rodape-acoes">
        <button type="button" onClick={() => navegar(-1)}>Voltar</button>
        <button type="button" className="primario" disabled={desatualizado || salvando} onClick={salvar}>
          {salvando ? "Salvando…" : "Salvar orçamento"}
        </button>
      </footer>
    </>
  );
}
