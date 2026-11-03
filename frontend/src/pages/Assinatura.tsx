import { useEffect, useState } from "react";
import { BotaoConfirmar } from "../components/BotaoConfirmar";
import { api } from "../lib/api";
import { ASSINATURA_ROTULO, brl, dataCurta, FATURA_ROTULO } from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { DadosAssinatura, Fatura, Plano, SituacaoAssinatura } from "../lib/tipos";

const FORMAS = [
  { id: "UNDEFINED", rotulo: "Escolher na fatura (Pix, boleto ou cartão)" },
  { id: "PIX", rotulo: "Pix" },
  { id: "BOLETO", rotulo: "Boleto" },
  { id: "CREDIT_CARD", rotulo: "Cartão de crédito" },
];

const PAGAS = new Set(["RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH"]);
/** Link de fatura só se for https (vem do Asaas, mas não custa conferir antes de pôr num href). */
const seguro = (link: string | null) => (link && link.startsWith("https://") ? link : null);

const limite = (n: number | null, unidade: string) => (n === null ? `${unidade} sem limite` : `até ${n} ${unidade}`);

/** Assinatura da fábrica: situação, planos, pagar pela fatura do Asaas, trocar de plano e cancelar. Só o dono. */
export function Assinatura() {
  const { atualizar } = useSessao();
  const [d, setD] = useState<DadosAssinatura | null>(null);
  const [plano, setPlano] = useState<Plano>("basico");
  const [documento, setDocumento] = useState("");
  const [forma, setForma] = useState("UNDEFINED");
  const [ocupado, setOcupado] = useState(false);
  const [msg, setMsg] = useState({ ok: "", erro: "" });

  const carregar = () =>
    api.get<DadosAssinatura>("/api/assinatura").then((r) => {
      setD(r);
      setPlano(r.situacao.plano);
      setDocumento((atual) => atual || r.cpf_cnpj);
    }).catch((e) => setMsg({ ok: "", erro: e.message }));
  useEffect(() => {
    carregar();
  }, []);

  async function acao(fn: () => Promise<string>) {
    setOcupado(true);
    setMsg({ ok: "", erro: "" });
    try {
      const ok = await fn();
      await Promise.all([carregar(), atualizar()]);
      setMsg({ ok, erro: "" });
    } catch (e) {
      setMsg({ ok: "", erro: (e as Error).message });
    } finally {
      setOcupado(false);
    }
  }

  if (!d) return msg.erro ? <p className="erro bloco-erro">{msg.erro}</p> : <p className="carregando">Carregando…</p>;
  const s = d.situacao;
  const aberta = d.faturas.find((f) => !PAGAS.has(f.status) && seguro(f.link));

  const assinar = (e: React.FormEvent) => {
    e.preventDefault();
    acao(async () => {
      const r = await api.post<{ link: string | null }>("/api/assinatura", { plano, cpf_cnpj: documento, forma });
      const link = seguro(r.link);
      if (link) window.open(link, "_blank", "noopener");
      return "Assinatura criada. A fatura abriu em outra aba; ela também fica aqui embaixo.";
    });
  };

  return (
    <>
      <header className="topo">
        <div>
          <h1>Assinatura</h1>
          <p className="sub">Plano da fábrica e pagamentos</p>
        </div>
      </header>

      <section className="bloco assinatura-situacao">
        <div>
          <span className={`selo assinatura-${s.status}`}>{ASSINATURA_ROTULO[s.status]}</span>
          <h2>{resumo(s)}</h2>
          {s.aviso && <p className={s.liberada ? "sub" : "erro"}>{s.aviso}</p>}
        </div>
        {aberta && (
          <a className="botao primario" href={aberta.link!} target="_blank" rel="noopener noreferrer">
            Pagar fatura de {dataCurta(aberta.vencimento)} · {brl(aberta.valor)}
          </a>
        )}
      </section>

      {msg.erro && <p className="erro bloco-erro">{msg.erro}</p>}
      {msg.ok && <p className="sucesso bloco-ok" role="status">{msg.ok}</p>}

      {s.status === "isenta" ? null : (
        <section className="bloco">
          <h2>{s.tem_assinatura ? "Trocar de plano" : "Escolha o plano"}</h2>
          <div className="planos" role="radiogroup" aria-label="Plano">
            {d.planos.map((p) => (
              <label key={p.id} className={`plano-cartao${plano === p.id ? " escolhido" : ""}`}>
                <input type="radio" name="plano" value={p.id} checked={plano === p.id} onChange={() => setPlano(p.id)} />
                <strong>{p.nome}</strong>
                <span className="plano-preco">{brl(p.valor)}<small>/mês</small></span>
                <span className="sub">{limite(p.usuarios, "usuários")} · {limite(p.projetos_mes, "projetos (OF) por mês")}</span>
                {p.id === s.plano && <span className="sub">Plano atual</span>}
              </label>
            ))}
          </div>

          {s.tem_assinatura ? (
            <div className="acoes">
              <button className="primario" disabled={ocupado || plano === s.plano}
                onClick={() => acao(async () => {
                  await api.post("/api/assinatura/plano", { plano });
                  return "Plano trocado. A próxima fatura já vem com o valor novo.";
                })}>
                Mudar para este plano
              </button>
            </div>
          ) : !d.cobranca_disponivel ? (
            <p className="vazio-mini">O pagamento on-line ainda não está ligado. Fale com o suporte do LajeCAD para assinar.</p>
          ) : (
            <form className="form-assinar" onSubmit={assinar}>
              <label>CPF ou CNPJ de quem paga *
                <input id="ass-documento" required inputMode="numeric" value={documento} onChange={(e) => setDocumento(e.target.value)} placeholder="00.000.000/0000-00" />
              </label>
              <label>Forma de pagamento
                <select id="ass-forma" value={forma} onChange={(e) => setForma(e.target.value)}>
                  {FORMAS.map((f) => <option key={f.id} value={f.id}>{f.rotulo}</option>)}
                </select>
              </label>
              <button className="primario" disabled={ocupado}>{ocupado ? "Criando…" : `Assinar por ${brl(d.planos.find((p) => p.id === plano)!.valor)}/mês`}</button>
              <p className="sub">
                {s.status === "teste" && s.liberada
                  ? `Nada é cobrado agora: a primeira fatura vence no fim do teste (${dataCurta(s.teste_ate!)}).`
                  : "A primeira fatura vence hoje; o sistema libera assim que o pagamento for confirmado."}
                {" "}Mensal, sem fidelidade. Se um pagamento atrasar, o sistema segue funcionando por {d.tolerancia_dias} dias.
              </p>
            </form>
          )}
        </section>
      )}

      {s.tem_assinatura && (
        <section className="bloco assinatura-faturas">
          <h2>Faturas</h2>
          {d.erro_faturas && <p className="erro">{d.erro_faturas}</p>}
          <Faturas faturas={d.faturas} />
          <div className="acoes">
            <BotaoConfirmar
              rotulo="Cancelar assinatura"
              pergunta={s.status === "teste" ? "Cancelar a assinatura? O teste continua até o fim." : "Cancelar a assinatura? O acesso continua até o fim do mês já pago."}
              confirmar="Sim, cancelar"
              aoConfirmar={() => acao(async () => {
                await api.del("/api/assinatura");
                return "Assinatura cancelada. Nenhuma nova fatura será gerada.";
              })}
            />
          </div>
        </section>
      )}
    </>
  );
}

function resumo(s: SituacaoAssinatura): string {
  const plano = { basico: "Básico", profissional: "Profissional", fabrica: "Fábrica" }[s.plano];
  if (s.status === "isenta") return `Plano ${plano}, sem mensalidade`;
  if (s.status === "teste" && s.tem_assinatura && s.liberada) return `Plano ${plano} assinado · a cobrança começa em ${dataCurta(s.teste_ate!)}`;
  if (s.status === "teste") return s.liberada ? `Teste grátis: ${s.dias_restantes} dia${s.dias_restantes === 1 ? "" : "s"} restante${s.dias_restantes === 1 ? "" : "s"}` : "Teste grátis encerrado";
  return `Plano ${plano}${s.valor ? ` · ${brl(s.valor)}/mês` : ""}`;
}

function Faturas({ faturas }: { faturas: Fatura[] }) {
  if (faturas.length === 0) return <p className="vazio-mini">A primeira fatura aparece aqui assim que o Asaas gerar.</p>;
  return (
    <div className="tabela-rolagem">
      <table className="tabela compacta">
        <thead><tr><th>Vencimento</th><th className="dir">Valor</th><th>Situação</th><th /></tr></thead>
        <tbody>
          {faturas.map((f) => (
            <tr key={f.id}>
              <td className="num">{dataCurta(f.vencimento)}</td>
              <td className="dir num">{brl(f.valor)}</td>
              <td><span className={`selo ${PAGAS.has(f.status) ? "aprovado" : f.status === "OVERDUE" ? "perdido" : "enviado"}`}>{FATURA_ROTULO[f.status] ?? f.status}</span></td>
              <td className="dir">{seguro(f.link) && <a href={seguro(f.link)!} target="_blank" rel="noopener noreferrer">{PAGAS.has(f.status) ? "Recibo" : "Pagar"}</a>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
