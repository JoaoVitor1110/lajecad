import { useState } from "react";
import { api, lerToken } from "../lib/api";
import { PAPEL_ROTULO } from "../lib/formato";
import { useSessao } from "../lib/sessao";
import type { Perfil } from "../lib/tipos";

export function Conta() {
  const { perfil, entrar } = useSessao();
  const [nome, setNome] = useState(perfil?.usuario.nome ?? "");
  const [senhas, setSenhas] = useState({ atual: "", nova: "", confirma: "" });
  const [msg, setMsg] = useState({ dados: "", senha: "", erro: "" });

  if (!perfil) return null;

  async function salvarNome(e: React.FormEvent) {
    e.preventDefault();
    try {
      const p = await api.put<Perfil>("/api/auth/eu", { nome });
      await entrar({ token: lerToken() ?? "", ...p });
      setMsg({ dados: "Nome atualizado.", senha: "", erro: "" });
    } catch (err) {
      setMsg({ dados: "", senha: "", erro: (err as Error).message });
    }
  }

  async function trocarSenha(e: React.FormEvent) {
    e.preventDefault();
    if (senhas.nova !== senhas.confirma) {
      setMsg({ dados: "", senha: "", erro: "A confirmação não confere com a nova senha." });
      return;
    }
    try {
      const r = await api.post<{ token: string }>("/api/auth/senha", { senha_atual: senhas.atual, nova: senhas.nova });
      await entrar(r);
      setSenhas({ atual: "", nova: "", confirma: "" });
      setMsg({ dados: "", senha: "Senha alterada. As outras sessões abertas foram encerradas.", erro: "" });
    } catch (err) {
      setMsg({ dados: "", senha: "", erro: (err as Error).message });
    }
  }

  return (
    <>
      <header className="topo">
        <div>
          <h1>Minha conta</h1>
          <p className="sub">
            {perfil.usuario.email} · {PAPEL_ROTULO[perfil.usuario.papel]}
            {perfil.empresa && ` · ${perfil.empresa.nome}`}
          </p>
        </div>
      </header>
      {msg.erro && <p className="erro bloco-erro">{msg.erro}</p>}

      <form className="bloco formulario estreito" onSubmit={salvarNome}>
        <h2>Seus dados</h2>
        <label>
          Nome
          <input id="conta-nome" value={nome} onChange={(e) => setNome(e.target.value)} required />
        </label>
        {msg.dados && <p className="sucesso">{msg.dados}</p>}
        <div><button className="primario">Salvar nome</button></div>
      </form>

      <form className="bloco formulario estreito" onSubmit={trocarSenha}>
        <h2>Trocar senha</h2>
        <label>
          Senha atual
          <input id="senha-atual" type="password" autoComplete="current-password" required value={senhas.atual} onChange={(e) => setSenhas({ ...senhas, atual: e.target.value })} />
        </label>
        <label>
          Nova senha (mínimo 8 caracteres)
          <input id="senha-nova" type="password" autoComplete="new-password" required minLength={8} value={senhas.nova} onChange={(e) => setSenhas({ ...senhas, nova: e.target.value })} />
        </label>
        <label>
          Repita a nova senha
          <input id="senha-confirma" type="password" autoComplete="new-password" required value={senhas.confirma} onChange={(e) => setSenhas({ ...senhas, confirma: e.target.value })} />
        </label>
        {msg.senha && <p className="sucesso">{msg.senha}</p>}
        <div><button className="primario">Trocar senha</button></div>
      </form>
    </>
  );
}
