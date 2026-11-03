import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, ErroApi, lerToken, salvarToken } from "./api";
import type { Perfil } from "./tipos";

interface ContextoSessao {
  perfil: Perfil | null;
  carregando: boolean;
  /** Não deu para falar com o servidor (deploy, rede). A sessão continua guardada. */
  semConexao: boolean;
  tentarDeNovo: () => void;
  /** Guarda o token e o perfil devolvidos pelo login, convite ou troca de fábrica. */
  entrar: (resposta: { token: string } & Partial<Perfil>) => Promise<void>;
  sair: () => void;
  /** Busca o perfil de novo (ex.: depois de assinar, para o aviso da assinatura mudar). */
  atualizar: () => Promise<void>;
  pode: (permissao: string) => boolean;
}

const Contexto = createContext<ContextoSessao | null>(null);

export function SessaoProvider({ children }: { children: React.ReactNode }) {
  const [perfil, setPerfil] = useState<Perfil | null>(null);
  const [carregando, setCarregando] = useState(!!lerToken());
  const [semConexao, setSemConexao] = useState(false);

  const carregar = useCallback(() => {
    if (!lerToken()) return;
    setCarregando(true);
    setSemConexao(false);
    api
      .get<Perfil>("/api/auth/eu")
      .then(setPerfil)
      .catch((e) => {
        // só 401 é sessão vencida; 502 no meio de um deploy ou a rede caindo não podem deslogar ninguém
        if (e instanceof ErroApi && e.status === 401) salvarToken(null);
        else setSemConexao(true);
      })
      .finally(() => setCarregando(false));
  }, []);
  useEffect(carregar, []);

  const entrar = useCallback(async (resposta: { token: string } & Partial<Perfil>) => {
    salvarToken(resposta.token);
    if (resposta.usuario && resposta.permissoes) {
      setPerfil({ usuario: resposta.usuario, empresa: resposta.empresa ?? null, permissoes: resposta.permissoes });
    } else {
      setPerfil(await api.get<Perfil>("/api/auth/eu"));
    }
  }, []);

  const sair = useCallback(() => {
    salvarToken(null);
    setPerfil(null);
  }, []);

  const atualizar = useCallback(async () => {
    setPerfil(await api.get<Perfil>("/api/auth/eu"));
  }, []);

  const pode = useCallback((p: string) => !!perfil?.permissoes.includes(p), [perfil]);

  return <Contexto.Provider value={{ perfil, carregando, semConexao, tentarDeNovo: carregar, entrar, sair, atualizar, pode }}>{children}</Contexto.Provider>;
}

export function useSessao() {
  const c = useContext(Contexto);
  if (!c) throw new Error("useSessao fora do SessaoProvider");
  return c;
}
