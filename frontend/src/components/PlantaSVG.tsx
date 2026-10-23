import { useEffect, useMemo, useRef, useState } from "react";
import type { Ambiente, Planta, Ponto, Vigota } from "../lib/tipos";

export interface EstiloAmbiente {
  cor?: string;
  rotulo?: string;
  selecionado?: boolean;
}

interface Props {
  planta: Planta;
  estilos?: Record<string, EstiloAmbiente>;
  vigotas?: { cor: string; lista: Vigota[] }[];
  aoClicarAmbiente?: (a: Ambiente) => void;
  interativo?: boolean;
  altura?: number | string;
}

const MARGEM = 0.6; // metros de folga em volta do desenho

type Vista = { x: number; y: number; w: number; h: number };

/** Retângulo que envolve os ambientes, já na coordenada da tela (Y para baixo). */
function envolver(ambientes: Ambiente[], alturaDesenho: number): Vista {
  const xs = ambientes.flatMap((a) => a.pontos.map((p) => p[0]));
  const ys = ambientes.flatMap((a) => a.pontos.map((p) => alturaDesenho - p[1]));
  const x = Math.min(...xs) - MARGEM;
  const y = Math.min(...ys) - MARGEM;
  return { x, y, w: Math.max(...xs) + MARGEM - x, h: Math.max(...ys) + MARGEM - y };
}

/** Planta em SVG com zoom (roda do mouse) e arrastar. Coordenadas em metros, Y para cima. */
export function PlantaSVG({ planta, estilos = {}, vigotas = [], aoClicarAmbiente, interativo = true, altura = 460 }: Props) {
  const [, , largura, alturaDesenho] = planta.limites;
  const tudo = useMemo<Vista>(
    () => ({ x: -MARGEM, y: -MARGEM, w: largura + 2 * MARGEM, h: alturaDesenho + 2 * MARGEM }),
    [largura, alturaDesenho],
  );
  // numa folha com várias plantas, cortes e carimbo, abre enquadrado nos ambientes com nome (as plantas baixas)
  const inicial = useMemo<Vista>(() => {
    const nomeados = planta.ambientes.filter((a) => a.com_nome);
    if (!nomeados.length || nomeados.length === planta.ambientes.length) return tudo;
    const foco = envolver(nomeados, alturaDesenho);
    return foco.w * foco.h < tudo.w * tudo.h * 0.8 ? foco : tudo;
  }, [planta.ambientes, alturaDesenho, tudo]);
  const [vista, setVista] = useState(inicial);
  const svgRef = useRef<SVGSVGElement>(null);
  const arraste = useRef<{ x: number; y: number; vista: typeof vista; moveu: boolean } | null>(null);

  useEffect(() => setVista(inicial), [inicial]);

  const fy = (y: number) => alturaDesenho - y;
  const pts = (p: Ponto[]) => p.map(([x, y]) => `${x},${fy(y)}`).join(" ");

  // tamanho de 1px da tela em metros, para textos e traços legíveis em qualquer zoom
  const [px, setPx] = useState(0.02);
  useEffect(() => {
    const el = svgRef.current;
    if (!el) return;
    const medir = () => {
      const r = el.getBoundingClientRect();
      if (r.width) setPx(Math.max(vista.w / r.width, vista.h / r.height));
    };
    medir();
    const obs = new ResizeObserver(medir);
    obs.observe(el);
    return () => obs.disconnect();
  }, [vista]);

  function noZoom(e: React.WheelEvent) {
    if (!interativo) return;
    const el = svgRef.current!;
    const r = el.getBoundingClientRect();
    const fator = e.deltaY > 0 ? 1.15 : 1 / 1.15;
    const mx = vista.x + ((e.clientX - r.left) / r.width) * vista.w;
    const my = vista.y + ((e.clientY - r.top) / r.height) * vista.h;
    setVista({ x: mx - (mx - vista.x) * fator, y: my - (my - vista.y) * fator, w: vista.w * fator, h: vista.h * fator });
  }

  function aoPressionar(e: React.PointerEvent) {
    if (!interativo) return;
    arraste.current = { x: e.clientX, y: e.clientY, vista, moveu: false };
  }

  function aoMover(e: React.PointerEvent) {
    const a = arraste.current;
    if (!a) return;
    const dx = e.clientX - a.x;
    const dy = e.clientY - a.y;
    if (!a.moveu && Math.hypot(dx, dy) < 4) return;
    if (!a.moveu) (e.currentTarget as Element).setPointerCapture(e.pointerId);
    a.moveu = true;
    const r = svgRef.current!.getBoundingClientRect();
    const escala = Math.max(a.vista.w / r.width, a.vista.h / r.height);
    setVista({ ...a.vista, x: a.vista.x - dx * escala, y: a.vista.y - dy * escala });
  }

  function aoSoltar() {
    setTimeout(() => (arraste.current = null), 0);
  }

  const clicar = (a: Ambiente) => {
    if (arraste.current?.moveu) return;
    aoClicarAmbiente?.(a);
  };

  return (
    <div className="planta" style={{ height: altura }}>
      <svg
        ref={svgRef}
        viewBox={`${vista.x} ${vista.y} ${vista.w} ${vista.h}`}
        preserveAspectRatio="xMidYMid meet"
        onWheel={noZoom}
        onPointerDown={aoPressionar}
        onPointerMove={aoMover}
        onPointerUp={aoSoltar}
        onPointerLeave={aoSoltar}
        role="img"
        aria-label="Planta do projeto"
      >
        {planta.ambientes.map((a) => {
          const est = estilos[a.id] ?? {};
          return (
            <polygon
              key={a.id}
              points={pts(a.pontos)}
              className={`ambiente${aoClicarAmbiente ? " clicavel" : ""}${est.selecionado ? " selecionado" : ""}`}
              style={est.cor ? { fill: est.cor, fillOpacity: est.selecionado ? 0.16 : 0.06, stroke: est.cor } : undefined}
              strokeWidth={est.selecionado ? 2.5 * px : 0}
              onClick={() => clicar(a)}
            />
          );
        })}

        <g className="linhas">
          {planta.linhas.map(([a, b], i) => (
            <line key={i} x1={a[0]} y1={fy(a[1])} x2={b[0]} y2={fy(b[1])} strokeWidth={1.1 * px} />
          ))}
        </g>

        {vigotas.map((grupo, gi) => (
          <g key={gi} stroke={grupo.cor} strokeLinecap="butt">
            {grupo.lista.map((v, i) => (
              <line key={i} x1={v.p1[0]} y1={fy(v.p1[1])} x2={v.p2[0]} y2={fy(v.p2[1])} strokeWidth={Math.max(0.12, 2 * px)} />
            ))}
          </g>
        ))}

        {planta.ambientes.map((a) => {
          const est = estilos[a.id];
          // rótulo só onde ajuda: face sem nome (corte, cobertura) só quando escolhida, e nome que não cabe na
          // largura do ambiente na tela só aparece com mais zoom, para os textos não se amontoarem
          if (a.com_nome === false && !est?.selecionado) return null;
          const xs = a.pontos.map((p) => p[0]);
          if ((Math.max(...xs) - Math.min(...xs)) / px < Math.min(a.nome.length, 14) * 7 && !est?.selecionado) return null;
          const cx = a.pontos.reduce((s, p) => s + p[0], 0) / a.pontos.length;
          const cy = a.pontos.reduce((s, p) => s + p[1], 0) / a.pontos.length;
          return (
            <g key={a.id} className="rotulo" pointerEvents="none" strokeWidth={4 * px}>
              <text x={cx} y={fy(cy)} fontSize={13 * px} textAnchor="middle">{a.nome}</text>
              <text x={cx} y={fy(cy) + 16 * px} fontSize={11 * px} textAnchor="middle" className="sub">
                {est?.rotulo ?? `${a.area_m2.toLocaleString("pt-BR")} m²`}
              </text>
            </g>
          );
        })}
      </svg>
      {interativo && (
        <div className="planta-controles">
          <button type="button" onClick={() => setVista(inicial)} title="Enquadrar a planta">Enquadrar</button>
          {inicial !== tudo && <button type="button" onClick={() => setVista(tudo)}>Folha inteira</button>}
          <span>Roda do mouse: zoom · arraste: mover</span>
        </div>
      )}
    </div>
  );
}
