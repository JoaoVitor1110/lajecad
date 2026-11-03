import { useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { CampoCliente } from "../components/CampoCliente";
import { CondicoesOrcamento } from "../components/CondicoesOrcamento";
import { TipoOrcamento } from "../components/TipoOrcamento";
import { api } from "../lib/api";
import { num, numeroOrcamento } from "../lib/formato";
import { atualizarPrecos, montarItens, precosMudaram, sistemasParaEditar } from "../lib/orcamento";
import type { ClienteDoOrcamento, Comodo, Configuracao, DadosOrcamento, OpcoesOrcamento, OrcamentoCompleto, Paginacao, Sistema } from "../lib/tipos";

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
/** Identifica os cômodos que entram no cálculo (os com vão e largura válidos). */
const chaveDe = (linhas: Linha[]) =>
  JSON.stringify(linhas.filter((l) => numero(l.vao) > 0.3 && numero(l.largura) > 0.3)
    .map((l) => [l.id, l.nome.trim() || "Laje", numero(l.vao), numero(l.largura), l.sistema_id]));
const texto = (v: number) => (v ? String(v).replace(".", ",") : "");

/**
 * Orçamento sem planta: o cliente informa os cômodos (vão × largura) e o sistema calcula tudo pela tabela da fábrica.
 * Com `existente`, abre um orçamento salvo para editar, mantendo os preços de quando ele foi feito.
 */
export function OrcamentoRapido({ existente }: { existente?: OrcamentoCompleto }) {
  const navegar = useNavigate();
  // "Novo orçamento para este cliente", da ficha do cliente
  const doCliente = (useLocation().state as { cliente?: { id: number; nome: string; telefone: string; cidade: string } } | null)?.cliente;
  const [sistemas, setSistemas] = useState<Sistema[]>([]);
  const [config, setConfig] = useState<Configuracao | null>(null);
  const [cliente, setCliente] = useState<ClienteDoOrcamento>({ cliente: "", obra: "", cidade: "", telefone: "" });
  const [linhas, setLinhas] = useState<Linha[]>([]);
  const [paginacao, setPaginacao] = useState<Paginacao | null>(null);
  const [calculando, setCalculando] = useState(false);
  const [opcoes, setOpcoes] = useState<OpcoesOrcamento>({
    incluir_concreto: false, incluir_tela: true, incluir_escoras: true, distancia_km: 0, margem_pct: 0, desconto_pct: 0,
  });
  const [erro, setErro] = useState("");
  const [salvando, setSalvando] = useState(false);
  const [atuais, setAtuais] = useState<{ config: Configuracao; sistemas: Sistema[] } | null>(null);
  const pedido = useRef(0);
  // com que cômodos a paginação na tela foi calculada: salvar só quando bate com os cômodos de agora
  const [chaveCalculada, setChaveCalculada] = useState<string | null>(null);
  // edição: a paginação salva vale para os cômodos como foram salvos (sem recalcular com a regra de hoje)
  const salvo = useRef<{ chave: string; paginacao: Paginacao } | null>(null);

  useEffect(() => {
    Promise.all([api.get<Sistema[]>("/api/sistemas"), api.get<Configuracao>("/api/configuracao")]).then(([s, c]) => {
      const ativos = s.filter((x) => x.ativo);
      setAtuais({ config: c, sistemas: ativos });
      if (existente) {
        const d = existente.dados;
        setCliente({ cliente: existente.cliente, obra: existente.obra, cidade: existente.cidade, telefone: existente.telefone,
          cliente_id: existente.cliente_id });
        setSistemas(sistemasParaEditar(d.sistemas, ativos));
        setConfig(d.config);
        setOpcoes(d.opcoes);
        sequencia = Math.max(sequencia, ...(d.comodos ?? []).map((c) => Number(c.id.replace(/\D/g, "")) || 0));
        // as medidas vêm do cômodo salvo; se faltarem, do retângulo paginado (largura em x, vão em y)
        const painel = (id: string) => d.paginacao.paineis.find((p) => p.id === id);
        const lado = (id: string, eixo: 0 | 1) => {
          const v = painel(id)?.pontos.map((pt) => pt[eixo]) ?? [0];
          return Math.round((Math.max(...v) - Math.min(...v)) * 100) / 100;
        };
        const iniciais = (d.comodos ?? []).map((c) => ({
          id: c.id, nome: c.nome, vao: texto(c.vao_m ?? lado(c.id, 1)), largura: texto(c.largura_m ?? lado(c.id, 0)),
          sistema_id: c.sistema_id ?? painel(c.id)?.sistema_id ?? ativos[0]?.id ?? 0,
        }));
        salvo.current = { chave: chaveDe(iniciais), paginacao: d.paginacao };
        setLinhas(iniciais);
        return;
      }
      setSistemas(ativos);
      if (doCliente) {
        setCliente({ cliente: doCliente.nome, telefone: doCliente.telefone, cidade: doCliente.cidade, obra: "", cliente_id: doCliente.id });
      }
      const padrao = ativos.find((x) => x.altura_cm === 16)?.id ?? ativos[0]?.id ?? 0;
      setLinhas([novaLinha(padrao, "Sala"), novaLinha(padrao, "Cozinha"), novaLinha(padrao, "Quarto")]);
      setConfig(c);
      setOpcoes((o) => ({ ...o, margem_pct: c.comercial.margem_padrao }));
    }).catch((e) => setErro(`Não foi possível carregar os sistemas e preços: ${e.message}`));
  }, [existente]);

  const mudouPreco = !!existente && !!atuais && !!config && precosMudaram(config, sistemas, atuais.config, atuais.sistemas);

  const validas = linhas.filter((l) => numero(l.vao) > 0.3 && numero(l.largura) > 0.3);
  const chave = chaveDe(linhas);

  // recalcula sozinho meio segundo depois da última alteração
  useEffect(() => {
    const meu = ++pedido.current; // resposta de um cálculo anterior que chegar depois é descartada
    if (salvo.current?.chave === chave) {
      setPaginacao(salvo.current.paginacao);
      setChaveCalculada(chave);
      setCalculando(false);
      return;
    }
    if (validas.length === 0) {
      setPaginacao(null);
      setChaveCalculada(chave);
      setCalculando(false);
      return;
    }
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
          setChaveCalculada(chave);
          setErro("");
        }
      } catch (e) {
        if (meu === pedido.current) {
          setChaveCalculada(null);
          setErro((e as Error).message);
        }
      } finally {
        if (meu === pedido.current) setCalculando(false);
      }
    }, 500);
    return () => clearTimeout(t);
  }, [chave]);

  const calculo = useMemo(
    () => (paginacao && config ? montarItens(paginacao, sistemas, config, opcoes) : null),
    [paginacao, sistemas, config, opcoes],
  );

  const mudar = (id: string, campo: keyof Linha, valor: string | number) =>
    setLinhas(linhas.map((l) => (l.id === id ? { ...l, [campo]: valor } : l)));

  const porId = (id: string) => paginacao?.paineis.find((p) => p.id === id);
  const avisos = paginacao?.paineis.flatMap((p) => p.resultado.avisos.map((a) => `${p.nome}: ${a}`)) ?? [];
  const desatualizado = calculando || !paginacao || chaveCalculada !== chave;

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
      const corpo = { ...cliente, status: existente?.status ?? "rascunho", area_m2: calculo!.area, total: calculo!.total, dados };
      const o = existente
        ? await api.put<OrcamentoCompleto>(`/api/orcamentos/${existente.id}`, corpo)
        : await api.post<OrcamentoCompleto>("/api/orcamentos", corpo);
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
          {existente && <p className="migalha">Orçamentos / {numeroOrcamento(existente.numero)}</p>}
          <h1>{existente ? `Editar orçamento ${numeroOrcamento(existente.numero)}` : "Orçamento rápido"}</h1>
          <p className="sub">
            {existente
              ? "Altere o cliente, os cômodos ou as condições. O número e a data do orçamento continuam os mesmos."
              : "Sem planta: informe os cômodos e o preço sai na hora. O projeto pode ser emitido depois da aprovação."}
          </p>
        </div>
        {!existente && <TipoOrcamento />}
      </header>

      {erro && <p className="erro bloco-erro">{erro}</p>}
      {mudouPreco && (
        <div className="aviso linha-aviso">
          <span>Os preços da fábrica mudaram desde este orçamento. Ele continua com os preços de quando foi feito.</span>
          <button type="button" className="pequeno" onClick={() => {
            setConfig(atuais!.config);
            setSistemas(atualizarPrecos(sistemas, atuais!.sistemas));
          }}>Usar preços atuais</button>
        </div>
      )}

      <section className="bloco formulario">
        <h2>Cliente</h2>
        <div className="grade-2">
          <label>Cliente *<CampoCliente id="r-cliente" valor={cliente} aoMudar={setCliente} /></label>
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

      {calculo && <CondicoesOrcamento opcoes={opcoes} setOpcoes={setOpcoes} calculo={calculo} catalogo={config?.adicionais ?? []} />}

      <footer className="rodape-acoes">
        <button type="button" onClick={() => navegar(-1)}>Voltar</button>
        <button type="button" className="primario" disabled={desatualizado || salvando} onClick={salvar}>
          {salvando ? "Salvando…" : existente ? "Salvar alterações" : "Salvar orçamento"}
        </button>
      </footer>
    </>
  );
}
