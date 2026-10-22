import { useEffect, useRef, useState } from "react";

export interface Serie {
  chave: string;
  nome: string;
  classe: string; // classe CSS com a cor da série
}

interface Props {
  titulo: string;
  dados: ({ rotulo: string } & Record<string, number | string>)[];
  series: Serie[];
  formatarEixo: (v: number) => string;
  formatarValor: (v: number) => string;
  altura?: number;
}

const M = { topo: 12, base: 28, esquerda: 64, direita: 8 };

/** Eixo com números redondos: 0, 5 mil, 10 mil... */
function marcas(max: number): number[] {
  if (max <= 0) return [0];
  const bruto = max / 4;
  const p = 10 ** Math.floor(Math.log10(bruto));
  const passo = [1, 2, 2.5, 5, 10].map((f) => f * p).find((s) => s >= bruto) ?? 10 * p;
  const n = Math.ceil(max / passo);
  return Array.from({ length: n + 1 }, (_, i) => i * passo);
}

/** Coluna com topo arredondado (4px) e base reta na linha do zero. */
function coluna(x: number, y: number, w: number, h: number) {
  if (h <= 0) return "";
  const r = Math.min(4, h, w / 2);
  return `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
}

/** Dica ao lado da faixa destacada (à direita; à esquerda perto da borda), sem cobrir as colunas dela. */
function posicaoDica(x0: number, banda: number, largura: number) {
  const LARGURA_DICA = 170;
  const direita = x0 + banda + 6;
  return direita + LARGURA_DICA <= largura ? direita : Math.max(0, x0 - LARGURA_DICA - 6);
}

/** Colunas agrupadas com legenda, dica ao passar o mouse ou focar, e visão em tabela. */
export function GraficoColunas({ titulo, dados, series, formatarEixo, formatarValor, altura = 240 }: Props) {
  const caixa = useRef<HTMLDivElement>(null);
  const [largura, setLargura] = useState(600);
  const [ativo, setAtivo] = useState<number | null>(null);
  const [tabela, setTabela] = useState(false);

  useEffect(() => {
    const el = caixa.current;
    if (!el) return;
    const obs = new ResizeObserver(([e]) => setLargura(Math.max(260, e.contentRect.width)));
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  const max = Math.max(0, ...dados.flatMap((d) => series.map((s) => Number(d[s.chave]) || 0)));
  const ticks = marcas(max);
  const topo = ticks[ticks.length - 1] || 1;
  const areaW = largura - M.esquerda - M.direita;
  const areaH = altura - M.topo - M.base;
  const banda = areaW / Math.max(1, dados.length);
  const larguraBarra = Math.max(4, Math.min(24, (banda * 0.7 - 2 * (series.length - 1)) / series.length));
  const grupo = larguraBarra * series.length + 2 * (series.length - 1);
  const y = (v: number) => M.topo + areaH - (v / topo) * areaH;
  // rótulos do eixo X: mostra todos se couberem, senão um sim, um não
  const salto = banda < 44 ? Math.ceil(44 / banda) : 1;
  const totais = series.map((s) => dados.reduce((t, d) => t + (Number(d[s.chave]) || 0), 0));

  return (
    <figure className="grafico">
      <figcaption className="grafico-topo">
        <h2>{titulo}</h2>
        <ul className="legenda-grafico">
          {series.map((s, i) => (
            <li key={s.chave}>
              <span className={`chave ${s.classe}`} />
              {s.nome}
              <strong className="mono">{formatarValor(totais[i])}</strong>
            </li>
          ))}
        </ul>
        <button type="button" className="pequeno" onClick={() => setTabela(!tabela)} aria-pressed={tabela}>
          {tabela ? "Ver gráfico" : "Ver tabela"}
        </button>
      </figcaption>

      {tabela ? (
        <div className="tabela-rolagem">
          <table className="tabela compacta">
            <thead>
              <tr><th>Período</th>{series.map((s) => <th key={s.chave} className="dir">{s.nome}</th>)}</tr>
            </thead>
            <tbody>
              {dados.map((d) => (
                <tr key={d.rotulo}>
                  <td>{d.rotulo}</td>
                  {series.map((s) => <td key={s.chave} className="dir mono">{formatarValor(Number(d[s.chave]) || 0)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="grafico-area" ref={caixa} style={{ height: altura }} onPointerLeave={() => setAtivo(null)}>
          <svg width={largura} height={altura} role="img" aria-label={`${titulo}. Use Tab para percorrer os períodos.`}>
            {ticks.map((t) => (
              <g key={t}>
                <line x1={M.esquerda} x2={largura - M.direita} y1={y(t)} y2={y(t)} className={t === 0 ? "eixo" : "grade"} />
                <text x={M.esquerda - 8} y={y(t)} dy="0.32em" textAnchor="end" className="marca">{formatarEixo(t)}</text>
              </g>
            ))}
            {dados.map((d, i) => {
              const x0 = M.esquerda + i * banda;
              const inicio = x0 + (banda - grupo) / 2;
              const descricao = `${d.rotulo}: ${series.map((s) => `${s.nome} ${formatarValor(Number(d[s.chave]) || 0)}`).join(", ")}`;
              return (
                <g key={d.rotulo}>
                  {ativo === i && <rect x={x0 + 1} y={M.topo} width={banda - 2} height={areaH} className="faixa-ativa" rx={4} />}
                  {series.map((s, j) => {
                    const v = Number(d[s.chave]) || 0;
                    return <path key={s.chave} d={coluna(inicio + j * (larguraBarra + 2), y(v), larguraBarra, y(0) - y(v))} className={s.classe} />;
                  })}
                  {i % salto === 0 && (
                    <text x={x0 + banda / 2} y={altura - 8} textAnchor="middle" className="marca">{d.rotulo}</text>
                  )}
                  <rect
                    x={x0}
                    y={M.topo}
                    width={banda}
                    height={areaH}
                    fill="transparent"
                    tabIndex={0}
                    aria-label={descricao}
                    onPointerMove={() => setAtivo(i)}
                    onFocus={() => setAtivo(i)}
                    onBlur={() => setAtivo(null)}
                    className="alvo"
                  />
                </g>
              );
            })}
          </svg>
          {ativo !== null && dados[ativo] && (
            <div
              className="dica"
              role="status"
              style={{ left: posicaoDica(M.esquerda + ativo * banda, banda, largura), top: 4 }}
            >
              <span className="dica-titulo">{dados[ativo].rotulo}</span>
              {series.map((s) => (
                <span key={s.chave} className="dica-linha">
                  <span className={`chave-linha ${s.classe}`} />
                  <strong className="mono">{formatarValor(Number(dados[ativo][s.chave]) || 0)}</strong>
                  <span>{s.nome}</span>
                </span>
              ))}
            </div>
          )}
        </div>
      )}
    </figure>
  );
}
