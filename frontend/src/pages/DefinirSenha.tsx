import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../lib/api";
import { useSessao } from "../lib/sessao";
import type { Perfil } from "../lib/tipos";
import { APP_NOME } from "../config";

interface InfoLink {
  tipo: "convite" | "redefinicao";
  nome: string;
  email: string;
  empresa: string | null;
}

/** Página aberta pelo link de convite ou de nova senha. */
export function DefinirSenha() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const navegar = useNavigate();
  const { entrar } = useSessao();
  const [info, setInfo] = useState<InfoLink | null>(null);
  const [invalido, setInvalido] = useState("");
  const [nome, setNome] = useState("");
  const [senha, setSenha] = useState("");
  const [confirma, setConfirma] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    if (!token) {
      setInvalido("Link incompleto. Abra o link exatamente como você recebeu.");
      return;
    }
    api
      .get<InfoLink>(`/api/auth/link/${encodeURIComponent(token)}`)
      .then((i) => {
        setInfo(i);
        setNome(i.nome);
      })
      .catch((e) => setInvalido(e.message));
  }, [token]);

  async function enviar(e: React.FormEvent) {
    e.preventDefault();
    if (senha !== confirma) {
      setErro("As duas senhas não conferem.");
      return;
    }
    setErro("");
    setEnviando(true);
    try {
      const r = await api.post<{ token: string } & Perfil>("/api/auth/definir-senha", { token, senha, nome });
      await entrar(r);
      navegar(r.empresa ? "/" : "/admin", { replace: true });
    } catch (err) {
      setErro((err as Error).message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="login">
      <form className="login-cartao" onSubmit={enviar}>
        <div className="marca grande">
          <span className="marca-icone" aria-hidden="true">
            <i /><i /><i /><i />
          </span>
          {APP_NOME}
        </div>
        {invalido ? (
          <>
            <p className="erro">{invalido}</p>
            <Link to="/login">Ir para o login</Link>
          </>
        ) : !info ? (
          <p className="carregando">Conferindo o link…</p>
        ) : (
          <>
            <p className="login-sub">
              {info.tipo === "convite"
                ? `Você foi convidado${info.empresa ? ` para a ${info.empresa}` : ""}. Crie sua senha para entrar.`
                : "Crie uma nova senha para a sua conta."}
              <br />
              <span className="mono">{info.email}</span>
            </p>
            {info.tipo === "convite" && (
              <label>
                Seu nome
                <input id="def-nome" value={nome} onChange={(e) => setNome(e.target.value)} required />
              </label>
            )}
            <label>
              Senha (mínimo 8 caracteres)
              <input id="def-senha" type="password" autoComplete="new-password" minLength={8} required value={senha} onChange={(e) => setSenha(e.target.value)} autoFocus />
            </label>
            <label>
              Repita a senha
              <input id="def-confirma" type="password" autoComplete="new-password" required value={confirma} onChange={(e) => setConfirma(e.target.value)} />
            </label>
            {erro && <p className="erro">{erro}</p>}
            <button className="primario" disabled={enviando}>{enviando ? "Salvando…" : "Salvar senha e entrar"}</button>
          </>
        )}
      </form>
    </div>
  );
}
