import { brl, num } from "../lib/formato";
import { centavos, type montarItens } from "../lib/orcamento";
import type { ItemAdicional, ItemCatalogo, OpcoesOrcamento } from "../lib/tipos";

/** Itens com preço, adicionais, opções (concreto, tela, escoras, frete, margem, desconto) e total do orçamento. */
export function CondicoesOrcamento({ opcoes, setOpcoes, calculo, catalogo = [] }: {
  opcoes: OpcoesOrcamento;
  setOpcoes: (o: OpcoesOrcamento) => void;
  calculo: ReturnType<typeof montarItens>;
  catalogo?: ItemCatalogo[];
}) {
  const numero = (campo: keyof OpcoesOrcamento, maximo = Infinity) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setOpcoes({ ...opcoes, [campo]: Math.min(maximo, Math.max(0, Number(e.target.value) || 0)) });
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
              {calculo.itens.map((i, n) => (
                <tr key={n}>
                  <td>{i.descricao}</td>
                  <td className="dir num">{num(i.quantidade)}</td>
                  <td>{i.unidade}</td>
                  <td className="dir num">{brl(i.preco)}</td>
                  <td className="dir num">{brl(i.total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Adicionais opcoes={opcoes} setOpcoes={setOpcoes} catalogo={catalogo} area={calculo.area} />
      </div>
      <div className="bloco painel-lateral">
        <h2>Condições</h2>
        <label className="check"><input id="op-concreto" type="checkbox" checked={opcoes.incluir_concreto} onChange={marcar("incluir_concreto")} /> Incluir concreto da capa</label>
        <label className="check"><input id="op-tela" type="checkbox" checked={opcoes.incluir_tela} onChange={marcar("incluir_tela")} /> Incluir tela soldada</label>
        <label className="check"><input id="op-escoras" type="checkbox" checked={opcoes.incluir_escoras} onChange={marcar("incluir_escoras")} /> Incluir locação de escoras</label>
        <div className="grade-3">
          <label>Distância (km)<input id="op-km" type="number" min={0} value={opcoes.distancia_km} onChange={numero("distancia_km")} /></label>
          <label>Margem (%)<input id="op-margem" type="number" min={0} value={opcoes.margem_pct} onChange={numero("margem_pct")} /></label>
          <label>Desconto (%)<input id="op-desc" type="number" min={0} max={100} value={opcoes.desconto_pct} onChange={numero("desconto_pct", 100)} /></label>
        </div>
        <dl className="totais">
          <div><dt>Subtotal</dt><dd className="num">{brl(calculo.subtotal)}</dd></div>
          <div><dt>Área</dt><dd className="num">{num(calculo.area)} m²</dd></div>
          <div><dt>Preço por m²</dt><dd className="num">{brl(calculo.area ? calculo.total / calculo.area : 0)}</dd></div>
          <div className="total"><dt>Total</dt><dd className="num">{brl(calculo.total)}</dd></div>
        </dl>
      </div>
    </section>
  );
}

let avulsos = 0;

/** Perguntas do catálogo da fábrica ("Vai ter viga?") e itens avulsos digitados pelo vendedor. */
function Adicionais({ opcoes, setOpcoes, catalogo, area }: {
  opcoes: OpcoesOrcamento;
  setOpcoes: (o: OpcoesOrcamento) => void;
  catalogo: ItemCatalogo[];
  area: number;
}) {
  const lista = opcoes.adicionais ?? [];
  const salvar = (nova: ItemAdicional[]) => setOpcoes({ ...opcoes, adicionais: nova });
  const doCatalogo = (c: ItemCatalogo) => lista.find((a) => a.catalogo_id === c.id);
  const mudar = (id: string, campos: Partial<ItemAdicional>) => salvar(lista.map((a) => (a.id === id ? { ...a, ...campos } : a)));
  const marcar = (c: ItemCatalogo, sim: boolean) =>
    salvar(sim
      ? [...lista, {
          id: `cat-${c.id}`, catalogo_id: c.id, descricao: c.nome, unidade: c.unidade, preco: c.preco,
          quantidade: c.calculo === "por_m2" ? centavos(area * c.fator) : 0, ...(c.calculo === "por_m2" ? { fator: c.fator } : {}),
        }]
      : lista.filter((a) => a.catalogo_id !== c.id));
  const ativos = catalogo.filter((c) => c.ativo || doCatalogo(c));
  // avulsos, e também os de um item que saiu do catálogo (continuam cobrados: precisam aparecer para poder tirar)
  const soltos = lista.filter((a) => !a.catalogo_id || !catalogo.some((c) => c.id === a.catalogo_id));
  const qtd = (a: ItemAdicional) => (a.fator !== undefined ? centavos(area * a.fator) : a.quantidade);

  return (
    <div className="adicionais">
      <h3>Itens adicionais</h3>
      {ativos.length > 0 && (
        <ul className="lista-adicionais">
          {ativos.map((c) => {
            const a = doCatalogo(c);
            return (
              <li key={c.id} className={a ? "marcado" : ""}>
                <label className="check">
                  <input type="checkbox" checked={!!a} onChange={(e) => marcar(c, e.target.checked)} aria-label={c.pergunta || c.nome} />
                  <span>{c.pergunta || c.nome}{c.pergunta && <span className="sub"> · {c.nome}</span>}</span>
                </label>
                {a && (
                  <div className="adicional-valores">
                    <label>Quantidade ({a.unidade})
                      <input type="number" step="any" min={0} className="num" value={qtd(a) || ""} aria-label={`Quantidade de ${c.nome}`}
                        onChange={(e) => mudar(a.id, { quantidade: Math.max(0, Number(e.target.value) || 0), fator: undefined })} />
                    </label>
                    <label>Preço (R$/{a.unidade})
                      <input type="number" step="any" min={0} className="num" value={a.preco} aria-label={`Preço de ${c.nome}`}
                        onChange={(e) => mudar(a.id, { preco: Math.max(0, Number(e.target.value) || 0) })} />
                    </label>
                    <span className="num adicional-total">{brl(centavos(qtd(a) * a.preco))}</span>
                  </div>
                )}
                {a?.fator !== undefined && <p className="sub adicional-nota">{num(area)} m² × {num(a.fator)} (acompanha a área das lajes)</p>}
              </li>
            );
          })}
        </ul>
      )}
      {soltos.length > 0 && (
        <div className="tabela-rolagem">
        <table className="tabela editavel tabela-avulsos">
          <thead><tr><th>Item avulso</th><th className="dir">Qtd.</th><th>Un.</th><th className="dir">Preço</th><th /></tr></thead>
          <tbody>
            {soltos.map((a) => (
              <tr key={a.id}>
                <td><input aria-label="Descrição do item avulso" value={a.descricao} placeholder="Ex.: Ferro 10 mm" onChange={(e) => mudar(a.id, { descricao: e.target.value })} /></td>
                <td><input aria-label="Quantidade do item avulso" type="number" step="any" min={0} className="num" value={a.quantidade || ""} onChange={(e) => mudar(a.id, { quantidade: Math.max(0, Number(e.target.value) || 0) })} /></td>
                <td><input aria-label="Unidade do item avulso" className="curto" value={a.unidade} onChange={(e) => mudar(a.id, { unidade: e.target.value })} /></td>
                <td><input aria-label="Preço do item avulso" type="number" step="any" min={0} className="num" value={a.preco || ""} onChange={(e) => mudar(a.id, { preco: Math.max(0, Number(e.target.value) || 0) })} /></td>
                <td><button type="button" className="pequeno perigo" aria-label={`Remover ${a.descricao || "item avulso"}`} onClick={() => salvar(lista.filter((x) => x.id !== a.id))}>Remover</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      )}
      <button type="button" className="pequeno" onClick={() => salvar([...lista, { id: `avulso-${Date.now()}-${++avulsos}`, descricao: "", unidade: "un", preco: 0, quantidade: 1 }])}>
        + Item avulso
      </button>
    </div>
  );
}
