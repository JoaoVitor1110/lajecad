import { useState } from "react";

interface Props {
  /** Texto do botão (ex.: "Excluir orçamento"). */
  rotulo: string;
  /** Pergunta mostrada depois do primeiro clique (ex.: "Excluir este orçamento?"). */
  pergunta: string;
  /** Texto do botão que confirma (ex.: "Sim, excluir"). */
  confirmar: string;
  aoConfirmar: () => unknown;
  pequeno?: boolean;
}

/**
 * Botão de ação destrutiva em dois passos: o primeiro clique só pergunta, a ação acontece no "Sim".
 * Fica na própria linha (sem janela do navegador), o que funciona igual no celular.
 */
export function BotaoConfirmar({ rotulo, pergunta, confirmar, aoConfirmar, pequeno = false }: Props) {
  const [perguntando, setPerguntando] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const tamanho = pequeno ? " pequeno" : "";

  if (!perguntando) {
    return <button type="button" className={`perigo${tamanho}`} onClick={() => setPerguntando(true)}>{rotulo}</button>;
  }
  return (
    // na versão pequena (linhas de tabela) a própria linha diz o que vai ser apagado: só os botões, sem quebrar
    <span className={`confirmar${tamanho}`} role="group" aria-label={pergunta} title={pergunta}>
      {!pequeno && <span>{pergunta}</span>}
      <button
        type="button"
        className={`perigo-cheio${tamanho}`}
        disabled={ocupado}
        autoFocus
        onClick={async () => {
          setOcupado(true);
          try {
            await aoConfirmar();
          } finally {
            setOcupado(false);
            setPerguntando(false);
          }
        }}
      >
        {pequeno ? "Sim" : confirmar}
      </button>
      <button type="button" className={tamanho.trim()} onClick={() => setPerguntando(false)}>{pequeno ? "Não" : "Voltar"}</button>
    </span>
  );
}
