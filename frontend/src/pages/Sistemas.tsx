import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { useSessao } from "../lib/sessao";
import type { Sistema } from "../lib/tipos";
import { BotaoConfirmar } from "../components/BotaoConfirmar";

type Campo = { chave: keyof Sistema; rotulo: string; tipo: "texto" | "numero"; passo?: string };

const CAMPOS: Campo[] = [
  { chave: "nome", rotulo: "Nome", tipo: "texto" },
  { chave: "altura_cm", rotulo: "Altura (cm)", tipo: "numero", passo: "1" },
  { chave: "enchimento", rotulo: "Enchimento", tipo: "texto" },
  { chave: "intereixo_m", rotulo: "Intereixo (m)", tipo: "numero", passo: "0.01" },
  { chave: "comp_bloco_m", rotulo: "Bloco (m)", tipo: "numero", passo: "0.01" },
  { chave: "consumo_concreto_m3m2", rotulo: "Concreto (m³/m²)", tipo: "numero", passo: "0.001" },
  { chave: "vao_max_m", rotulo: "Vão máx. (m)", tipo: "numero", passo: "0.1" },
  { chave: "preco_vigota_m", rotulo: "Vigota (R$/m)", tipo: "numero", passo: "0.01" },
  { chave: "preco_bloco_un", rotulo: "Bloco (R$/un)", tipo: "numero", passo: "0.01" },
  { chave: "peso_vigota_kg_m", rotulo: "Vigota (kg/m)", tipo: "numero", passo: "0.1" },
  { chave: "peso_bloco_kg", rotulo: "Bloco (kg/un)", tipo: "numero", passo: "0.01" },
];

const NOVO: Omit<Sistema, "id"> = {
  nome: "Novo sistema", altura_cm: 16, enchimento: "EPS", intereixo_m: 0.42, comp_bloco_m: 1, consumo_concreto_m3m2: 0.065,
  vao_max_m: 5, preco_vigota_m: 0, preco_bloco_un: 0, peso_vigota_kg_m: 10.5, peso_bloco_kg: 0.35, ativo: 1,
};

export function Sistemas() {
  const pode = useSessao().pode("precos.editar");
  const [lista, setLista] = useState<Sistema[]>([]);
  const [editados, setEditados] = useState<Set<number>>(new Set());
  const [msg, setMsg] = useState("");

  const carregar = () => api.get<Sistema[]>("/api/sistemas").then((s) => setLista(s.filter((x) => x.ativo)));
  useEffect(() => {
    carregar();
  }, []);

  function alterar(id: number, campo: Campo, valor: string) {
    setLista(lista.map((s) => (s.id === id ? { ...s, [campo.chave]: campo.tipo === "numero" ? Number(valor) : valor } : s)));
    setEditados(new Set(editados).add(id));
    setMsg("");
  }

  async function salvar() {
    await Promise.all(lista.filter((s) => editados.has(s.id)).map(({ id, ...resto }) => api.put(`/api/sistemas/${id}`, resto)));
    setEditados(new Set());
    setMsg("Preços salvos. Os próximos orçamentos já usam os novos valores.");
  }

  async function adicionar() {
    await api.post("/api/sistemas", NOVO);
    await carregar();
  }

  async function remover(id: number) {
    await api.del(`/api/sistemas/${id}`);
    await carregar();
  }

  return (
    <>
      <header className="topo">
        <div>
          <h1>Sistemas & preços</h1>
          <p className="sub">Tipos de laje que a fábrica vende, com a tabela técnica e os preços de cada um.</p>
        </div>
        {pode && (
          <div className="acoes">
            <button onClick={adicionar}>Adicionar sistema</button>
            <button className="primario" disabled={editados.size === 0} onClick={salvar}>Salvar alterações</button>
          </div>
        )}
      </header>
      {pode ? (
        <p className="aviso">Os valores iniciais são exemplos. Substitua pela tabela técnica e pelos preços da sua fábrica.</p>
      ) : (
        <p className="sub">Só o dono e o gerente alteram preços. Você está vendo a tabela atual.</p>
      )}
      {msg && <p className="sucesso">{msg}</p>}
      <section className="bloco">
        <div className="tabela-rolagem">
          <table className="tabela editavel">
            <thead>
              <tr>
                {CAMPOS.map((c) => <th key={c.chave}>{c.rotulo}</th>)}
                <th />
              </tr>
            </thead>
            <tbody>
              {lista.map((s) => (
                <tr key={s.id} className={editados.has(s.id) ? "editado" : ""}>
                  {CAMPOS.map((c) => (
                    <td key={c.chave}>
                      <input
                        id={`s${s.id}-${c.chave}`}
                        aria-label={`${c.rotulo} de ${s.nome}`}
                        type={c.tipo === "numero" ? "number" : "text"}
                        step={c.passo}
                        value={String(s[c.chave])}
                        onChange={(e) => alterar(s.id, c, e.target.value)}
                        className={c.tipo === "numero" ? "num" : ""}
                        readOnly={!pode}
                      />
                    </td>
                  ))}
                  <td>{pode && <BotaoConfirmar pequeno rotulo="Remover" pergunta={`Remover ${s.nome}?`} confirmar="Sim, remover" aoConfirmar={() => remover(s.id)} />}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
