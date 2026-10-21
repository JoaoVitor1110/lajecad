import { useEffect, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { useSessao } from "../lib/sessao";
import type { Perfil } from "../lib/tipos";
import { APP_NOME } from "../config";

export function Login() {
  const navegar = useNavigate();
  const { perfil, entrar } = useSessao();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [permiteCadastro, setPermiteCadastro] = useState(false);

  useEffect(() => {
    api.get<{ permite_cadastro: boolean }>("/api/auth/publico").then((r) => setPermiteCadastro(r.permite_cadastro)).catch(() => {});
  }, []);

  if (perfil) return <Navigate to={perfil.empresa ? "/" : "/admin"} replace />;

  async function enviar(e: React.FormEvent) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      const r = await api.post<{ token: string } & Perfil>("/api/auth/login", { email, senha });
      await entrar(r);
      navegar(r.empresa ? "/" : "/admin");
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
        <p className="login-sub">Do projeto do arquiteto ao orçamento da laje, em minutos.</p>
        <label>
          E-mail
          <input id="login-email" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus />
        </label>
        <label>
          Senha
          <input id="login-senha" type="password" autoComplete="current-password" value={senha} onChange={(e) => setSenha(e.target.value)} required />
        </label>
        {erro && <p className="erro">{erro}</p>}
        <button className="primario" disabled={enviando}>{enviando ? "Entrando…" : "Entrar"}</button>
        <p className="login-rodape">
          Esqueceu a senha? Peça um novo link ao responsável pela sua fábrica.
          {permiteCadastro && (
            <>
              <br />
              Sua fábrica ainda não usa o {APP_NOME}? <Link to="/cadastro">Criar conta</Link>
            </>
          )}
        </p>
      </form>
    </div>
  );
}
