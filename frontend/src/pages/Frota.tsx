import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { useSessao } from "../lib/sessao";
import type { MembroEquipe, Veiculo } from "../lib/tipos";

const TIPOS = ["Munck", "Truck", "Toco", "VUC", "Carreta", "Utilitário"];

/** Cadastro dos veículos e da equipe de entrega (motoristas e ajudantes). */
export function Frota() {
  const pode = useSessao().pode("logistica.editar");
  const [veiculos, setVeiculos] = useState<Veiculo[]>([]);
  const [equipe, setEquipe] = useState<MembroEquipe[]>([]);
  const [novoV, setNovoV] = useState({ nome: "", placa: "", tipo: "Truck", capacidade_kg: "" });
  const [novoM, setNovoM] = useState({ nome: "", funcao: "motorista" as MembroEquipe["funcao"], telefone: "" });
  const [editados, setEditados] = useState<Set<string>>(new Set());
  const [msg, setMsg] = useState({ ok: "", erro: "" });

  const carregar = () => {
    const falhou = (e: Error) => setMsg({ ok: "", erro: e.message });
    api.get<Veiculo[]>("/api/veiculos").then(setVeiculos).catch(falhou);
    api.get<MembroEquipe[]>("/api/equipe").then(setEquipe).catch(falhou);
  };
  useEffect(carregar, []);

  async function acao(fn: () => Promise<unknown>, ok: string) {
    setMsg({ ok: "", erro: "" });
    try {
      await fn();
      setMsg({ ok, erro: "" });
      carregar();
    } catch (e) {
      setMsg({ ok: "", erro: (e as Error).message });
    }
  }

  const marcar = (chave: string) => setEditados(new Set(editados).add(chave));
  const mudarV = (id: number, campo: keyof Veiculo, valor: string | number | boolean) => {
    setVeiculos(veiculos.map((v) => (v.id === id ? { ...v, [campo]: valor } : v)));
    marcar(`v${id}`);
  };
  const mudarM = (id: number, campo: keyof MembroEquipe, valor: string | boolean) => {
    setEquipe(equipe.map((m) => (m.id === id ? { ...m, [campo]: valor } : m)));
    marcar(`m${id}`);
  };
  const salvarV = (v: Veiculo) => acao(async () => {
    const { id, ...resto } = v;
    await api.put(`/api/veiculos/${id}`, resto);
    const n = new Set(editados); n.delete(`v${id}`); setEditados(n);
  }, "Veículo salvo.");
  const salvarM = (m: MembroEquipe) => acao(async () => {
    const { id, ...resto } = m;
    await api.put(`/api/equipe/${id}`, resto);
    const n = new Set(editados); n.delete(`m${id}`); setEditados(n);
  }, "Cadastro salvo.");

  return (
    <>
      <header className="topo">
        <div>
          <p className="migalha"><Link to="/logistica">Logística</Link> / Frota & equipe</p>
          <h1>Frota & equipe</h1>
          <p className="sub">Veículos com a capacidade de carga, e as pessoas que fazem as entregas (não precisam ter login).</p>
        </div>
      </header>
      {msg.erro && <p className="erro bloco-erro">{msg.erro}</p>}
      {msg.ok && <p className="sucesso">{msg.ok}</p>}

      <section className="bloco">
        <h2>Veículos</h2>
        {pode && (
          <form className="form-linha" onSubmit={(e) => {
            e.preventDefault();
            acao(async () => {
              await api.post("/api/veiculos", { ...novoV, capacidade_kg: Number(novoV.capacidade_kg) || 0 });
              setNovoV({ nome: "", placa: "", tipo: "Truck", capacidade_kg: "" });
            }, "Veículo cadastrado.");
          }}>
            <label>Modelo / apelido *<input id="v-nome" required value={novoV.nome} onChange={(e) => setNovoV({ ...novoV, nome: e.target.value })} placeholder="Ex.: VW 24.250 Munck" /></label>
            <label>Placa<input id="v-placa" value={novoV.placa} onChange={(e) => setNovoV({ ...novoV, placa: e.target.value })} placeholder="ABC1D23" /></label>
            <label>Tipo
              <select id="v-tipo" value={novoV.tipo} onChange={(e) => setNovoV({ ...novoV, tipo: e.target.value })}>
                {TIPOS.map((t) => <option key={t}>{t}</option>)}
              </select>
            </label>
            <label>Capacidade (kg)<input id="v-cap" inputMode="numeric" value={novoV.capacidade_kg} onChange={(e) => setNovoV({ ...novoV, capacidade_kg: e.target.value })} placeholder="8000" /></label>
            <button className="primario">Adicionar</button>
          </form>
        )}
        {veiculos.length === 0 ? (
          <p className="vazio-mini">Nenhum veículo cadastrado.</p>
        ) : (
          <div className="tabela-rolagem">
            <table className="tabela editavel">
              <thead><tr><th>Modelo / apelido</th><th>Placa</th><th>Tipo</th><th>Capacidade (kg)</th><th>Ativo</th><th /></tr></thead>
              <tbody>
                {veiculos.map((v) => (
                  <tr key={v.id} className={`${editados.has(`v${v.id}`) ? "editado" : ""} ${v.ativo ? "" : "inativo"}`}>
                    <td><input id={`vn-${v.id}`} aria-label="Modelo" readOnly={!pode} value={v.nome} onChange={(e) => mudarV(v.id, "nome", e.target.value)} /></td>
                    <td><input id={`vp-${v.id}`} aria-label="Placa" readOnly={!pode} className="num" value={v.placa} onChange={(e) => mudarV(v.id, "placa", e.target.value)} /></td>
                    <td>
                      <select id={`vt-${v.id}`} aria-label="Tipo" disabled={!pode} value={v.tipo} onChange={(e) => mudarV(v.id, "tipo", e.target.value)}>
                        {[...new Set([v.tipo, ...TIPOS])].filter(Boolean).map((t) => <option key={t}>{t}</option>)}
                      </select>
                    </td>
                    <td><input id={`vc-${v.id}`} aria-label="Capacidade" readOnly={!pode} className="num" type="number" value={v.capacidade_kg} onChange={(e) => mudarV(v.id, "capacidade_kg", Number(e.target.value))} /></td>
                    <td><input id={`va-${v.id}`} aria-label="Ativo" type="checkbox" disabled={!pode} checked={v.ativo} onChange={(e) => mudarV(v.id, "ativo", e.target.checked)} /></td>
                    <td>{pode && editados.has(`v${v.id}`) && <button className="pequeno primario" onClick={() => salvarV(v)}>Salvar</button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="bloco">
        <h2>Equipe de entrega</h2>
        {pode && (
          <form className="form-linha" onSubmit={(e) => {
            e.preventDefault();
            acao(async () => {
              await api.post("/api/equipe", novoM);
              setNovoM({ nome: "", funcao: novoM.funcao, telefone: "" });
            }, "Pessoa cadastrada.");
          }}>
            <label>Nome *<input id="m-nome" required value={novoM.nome} onChange={(e) => setNovoM({ ...novoM, nome: e.target.value })} /></label>
            <label>Função
              <select id="m-funcao" value={novoM.funcao} onChange={(e) => setNovoM({ ...novoM, funcao: e.target.value as MembroEquipe["funcao"] })}>
                <option value="motorista">Motorista</option>
                <option value="ajudante">Ajudante</option>
              </select>
            </label>
            <label>Telefone<input id="m-tel" value={novoM.telefone} onChange={(e) => setNovoM({ ...novoM, telefone: e.target.value })} placeholder="(00) 00000-0000" /></label>
            <button className="primario">Adicionar</button>
          </form>
        )}
        {equipe.length === 0 ? (
          <p className="vazio-mini">Ninguém cadastrado ainda.</p>
        ) : (
          <div className="tabela-rolagem">
            <table className="tabela editavel">
              <thead><tr><th>Nome</th><th>Função</th><th>Telefone</th><th>Ativo</th><th /></tr></thead>
              <tbody>
                {equipe.map((m) => (
                  <tr key={m.id} className={`${editados.has(`m${m.id}`) ? "editado" : ""} ${m.ativo ? "" : "inativo"}`}>
                    <td><input id={`mn-${m.id}`} aria-label="Nome" readOnly={!pode} value={m.nome} onChange={(e) => mudarM(m.id, "nome", e.target.value)} /></td>
                    <td>
                      <select id={`mf-${m.id}`} aria-label="Função" disabled={!pode} value={m.funcao} onChange={(e) => mudarM(m.id, "funcao", e.target.value)}>
                        <option value="motorista">Motorista</option>
                        <option value="ajudante">Ajudante</option>
                      </select>
                    </td>
                    <td><input id={`mt-${m.id}`} aria-label="Telefone" readOnly={!pode} value={m.telefone} onChange={(e) => mudarM(m.id, "telefone", e.target.value)} /></td>
                    <td><input id={`ma-${m.id}`} aria-label="Ativo" type="checkbox" disabled={!pode} checked={m.ativo} onChange={(e) => mudarM(m.id, "ativo", e.target.checked)} /></td>
                    <td>{pode && editados.has(`m${m.id}`) && <button className="pequeno primario" onClick={() => salvarM(m)}>Salvar</button>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
