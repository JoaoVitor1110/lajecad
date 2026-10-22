import type { Configuracao } from "../lib/tipos";

interface Props {
  fabrica: Configuracao["fabrica"];
  logoUrl?: string | null;
  titulo: string;
  numero: string;
  linhas: string[];
}

/** Cabeçalho da proposta e do projeto: logo e dados da fábrica à esquerda, número do documento à direita. */
export function CabecalhoDocumento({ fabrica, logoUrl, titulo, numero, linhas }: Props) {
  return (
    <header className="proposta-cabecalho">
      <div className="cabecalho-fabrica">
        {logoUrl && <img src={logoUrl} alt={`Logo ${fabrica.nome}`} className="logo-documento" />}
        <div>
          <h2>{fabrica.nome}</h2>
          <p>CNPJ {fabrica.cnpj} · {fabrica.cidade}</p>
          <p>{fabrica.telefone} · {fabrica.email}</p>
        </div>
      </div>
      <div className="proposta-num">
        <span>{titulo}</span>
        <strong>{numero}</strong>
        {linhas.map((l) => <span key={l}>{l}</span>)}
      </div>
    </header>
  );
}
