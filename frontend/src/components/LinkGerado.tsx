import { useRef, useState } from "react";
import { APP_NOME } from "../config";

interface Props {
  token: string;
  tipo: "convite" | "redefinicao";
  nome?: string;
  /** Endereço para onde o link já foi mandado por e-mail (quando o envio está configurado e deu certo). */
  enviadoPara?: string | null;
  aoFechar: () => void;
}

/** Mostra o link de convite ou de nova senha para copiar ou mandar por WhatsApp. */
export function LinkGerado({ token, tipo, nome, enviadoPara, aoFechar }: Props) {
  const url = `${window.location.origin}/definir-senha?token=${encodeURIComponent(token)}`;
  const campo = useRef<HTMLInputElement>(null);
  const [copiado, setCopiado] = useState(false);
  const mensagem =
    tipo === "convite"
      ? `Olá${nome ? `, ${nome}` : ""}! Você foi convidado para o ${APP_NOME}. Crie sua senha neste link: ${url}`
      : `Olá${nome ? `, ${nome}` : ""}! Use este link para criar uma nova senha no ${APP_NOME}: ${url}`;

  async function copiar() {
    try {
      await navigator.clipboard.writeText(url);
      setCopiado(true);
    } catch {
      campo.current?.select();
    }
  }

  return (
    <div className="link-gerado" role="status">
      <div>
        <strong>
          {enviadoPara
            ? `${tipo === "convite" ? "Convite enviado" : "Link de nova senha enviado"} por e-mail para ${enviadoPara}`
            : tipo === "convite" ? "Convite criado" : "Link de nova senha criado"}
        </strong>
        <p className="sub">
          {enviadoPara ? "Se a pessoa não encontrar o e-mail, mande este mesmo link por WhatsApp. " : `Envie este link para ${nome || "a pessoa"}. `}
          Ele vale {tipo === "convite" ? "7 dias" : "48 horas"} e só pode ser usado uma vez.
        </p>
      </div>
      <div className="link-linha">
        <input id="link-gerado" ref={campo} readOnly value={url} onFocus={(e) => e.target.select()} className="num" />
        <button type="button" onClick={copiar}>{copiado ? "Copiado" : "Copiar"}</button>
        <a className="botao" href={`https://wa.me/?text=${encodeURIComponent(mensagem)}`} target="_blank" rel="noreferrer">
          WhatsApp
        </a>
      </div>
      <button type="button" className="fechar" onClick={aoFechar} aria-label="Fechar">Fechar</button>
    </div>
  );
}
