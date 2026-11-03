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
  const [esqueci, setEsqueci] = useState<"fechado" | "aberto" | "enviado" | "sem-email">("fechado");

  useEffect(() => {
    api.get<{ permite_cadastro: boolean }>("/api/auth/publico").then((r) => setPermiteCadastro(r.permite_cadastro)).catch(() => {});
  }, []);

  async function pedirLink(e: React.FormEvent) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      const r = await api.post<{ email_disponivel: boolean }>("/api/auth/esqueci-senha", { email });
      setEsqueci(r.email_disponivel ? "enviado" : "sem-email");
    } catch (err) {
      setErro((err as Error).message);
    } finally {
      setEnviando(false);
    }
  }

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

  const marca = (
    <div className="marca grande">
      <span className="marca-icone" aria-hidden="true">
        <i /><i /><i /><i />
      </span>
      {APP_NOME}
    </div>
  );

  if (esqueci !== "fechado") {
    return (
      <div className="login">
        <form className="login-cartao" onSubmit={pedirLink}>
          {marca}
          <h2>Esqueci minha senha</h2>
          {esqueci === "aberto" && (
            <>
              <p className="login-sub">Informe seu e-mail. Se ele tiver acesso, você recebe um link para criar uma nova senha.</p>
              <label>
                E-mail
                <input id="esqueci-email" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus />
              </label>
              {erro && <p className="erro">{erro}</p>}
              <button className="primario" disabled={enviando}>{enviando ? "Enviando…" : "Enviar link"}</button>
            </>
          )}
          {esqueci === "enviado" && (
            <p className="sucesso" role="status">Se {email} tiver acesso, o link chega em instantes. Confira também a caixa de spam.</p>
          )}
          {esqueci === "sem-email" && (
            <p className="aviso" role="status">
              O envio de e-mail ainda não está configurado. Peça um link de nova senha ao responsável pela sua fábrica
              (em Usuários › Link de nova senha).
            </p>
          )}
          <p className="login-rodape"><button type="button" className="link" onClick={() => setEsqueci("fechado")}>Voltar para o login</button></p>
        </form>
      </div>
    );
  }

  return (
    <div className="login">
      <form className="login-cartao" onSubmit={enviar}>
        {marca}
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
          <button type="button" className="link" onClick={() => { setErro(""); setEsqueci("aberto"); }}>Esqueci minha senha</button>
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
