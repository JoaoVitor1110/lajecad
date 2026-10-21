import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { useSessao } from "../lib/sessao";
import type { Perfil } from "../lib/tipos";
import { APP_NOME } from "../config";

/** Cadastro de uma fábrica nova pela própria fábrica (só aparece com PERMITIR_CADASTRO=true). */
export function Cadastro() {
  const navegar = useNavigate();
  const { entrar } = useSessao();
  const [aberto, setAberto] = useState<boolean | null>(null);
  const [dados, setDados] = useState({ empresa: "", cnpj: "", nome: "", email: "", senha: "" });
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    api.get<{ permite_cadastro: boolean }>("/api/auth/publico").then((r) => setAberto(r.permite_cadastro)).catch(() => setAberto(false));
  }, []);

  const campo = (k: keyof typeof dados) => (e: React.ChangeEvent<HTMLInputElement>) => setDados({ ...dados, [k]: e.target.value });

  async function enviar(e: React.FormEvent) {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      await entrar(await api.post<{ token: string } & Perfil>("/api/auth/cadastro", dados));
      navegar("/", { replace: true });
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
        {aberto === false ? (
          <>
            <p className="login-sub">O cadastro está fechado. Fale com a equipe do {APP_NOME} para criar a conta da sua fábrica.</p>
            <Link to="/login">Voltar ao login</Link>
          </>
        ) : (
          <>
            <p className="login-sub">Crie a conta da sua fábrica. Você entra como dono e pode convidar a equipe depois.</p>
            <label>Nome da fábrica *<input id="cad-empresa" required value={dados.empresa} onChange={campo("empresa")} /></label>
            <label>CNPJ<input id="cad-cnpj" value={dados.cnpj} onChange={campo("cnpj")} /></label>
            <label>Seu nome *<input id="cad-nome" required value={dados.nome} onChange={campo("nome")} /></label>
            <label>E-mail *<input id="cad-email" type="email" autoComplete="username" required value={dados.email} onChange={campo("email")} /></label>
            <label>Senha (mínimo 8 caracteres) *<input id="cad-senha" type="password" autoComplete="new-password" minLength={8} required value={dados.senha} onChange={campo("senha")} /></label>
            {erro && <p className="erro">{erro}</p>}
            <button className="primario" disabled={enviando}>{enviando ? "Criando…" : "Criar conta"}</button>
            <p className="login-rodape">Já tem conta? <Link to="/login">Entrar</Link></p>
          </>
        )}
      </form>
    </div>
  );
}
