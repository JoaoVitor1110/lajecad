import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, salvarToken } from "../lib/api";
import { APP_NOME } from "../config";

export function Login() {
  const navegar = useNavigate();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function entrar(e: React.FormEvent) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      const r = await api.post<{ token: string }>("/api/auth/login", { email, senha });
      salvarToken(r.token);
      navegar("/");
    } catch (err) {
      setErro((err as Error).message);
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="login">
      <form className="login-cartao" onSubmit={entrar}>
        <div className="marca grande">
          <span className="marca-icone" aria-hidden="true">
            <i /><i /><i /><i />
          </span>
          {APP_NOME}
        </div>
        <p className="login-sub">Do projeto do arquiteto ao orçamento da laje, em minutos.</p>
        <label>
          E-mail
          <input id="login-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus />
        </label>
        <label>
          Senha
          <input id="login-senha" type="password" value={senha} onChange={(e) => setSenha(e.target.value)} required />
        </label>
        {erro && <p className="erro">{erro}</p>}
        <button className="primario" disabled={enviando}>{enviando ? "Entrando…" : "Entrar"}</button>
      </form>
    </div>
  );
}
