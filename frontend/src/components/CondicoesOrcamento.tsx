import { brl, num } from "../lib/formato";
import type { montarItens } from "../lib/orcamento";
import type { OpcoesOrcamento } from "../lib/tipos";

/** Itens com preço, opções (concreto, tela, escoras, frete, margem, desconto) e total do orçamento. */
export function CondicoesOrcamento({ opcoes, setOpcoes, calculo }: {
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
