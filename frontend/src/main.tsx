import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { SessaoProvider, useSessao } from "./lib/sessao";
import { Login } from "./pages/Login";
import { Cadastro } from "./pages/Cadastro";
import { DefinirSenha } from "./pages/DefinirSenha";
import { Painel } from "./pages/Painel";
import { Orcamentos } from "./pages/Orcamentos";
import { NovoOrcamento } from "./pages/NovoOrcamento";
import { OrcamentoRapido } from "./pages/OrcamentoRapido";
import { EditarOrcamento } from "./pages/EditarOrcamento";
import { ClienteDetalhe, Clientes } from "./pages/Clientes";
import { Atividade } from "./pages/Atividade";
import { EmitirProjeto } from "./pages/EmitirProjeto";
import { Projetos, ProjetoDetalhe } from "./pages/Projetos";
import { OrcamentoDetalhe } from "./pages/OrcamentoDetalhe";
import { Sistemas } from "./pages/Sistemas";
import { Configuracoes } from "./pages/Configuracoes";
import { Usuarios } from "./pages/Usuarios";
import { Assinatura } from "./pages/Assinatura";
import { Conta } from "./pages/Conta";
import { Empresas } from "./pages/Empresas";
import { Logistica } from "./pages/Logistica";
import { EntregaForm } from "./pages/EntregaForm";
import { EntregaDetalhe } from "./pages/EntregaDetalhe";
import { Frota } from "./pages/Frota";
import "./styles.css";

function Protegido() {
  const { perfil, carregando, semConexao, tentarDeNovo } = useSessao();
  if (carregando) return <p className="carregando tela-cheia">Carregando…</p>;
  if (semConexao) {
    return (
      <div className="tela-cheia sem-conexao" role="alert">
        <p><strong>Sem conexão com o servidor.</strong> Pode ser uma atualização do sistema ou a internet. Seus dados estão salvos.</p>
        <button className="primario" onClick={tentarDeNovo}>Tentar de novo</button>
      </div>
    );
  }
  if (!perfil) return <Navigate to="/login" replace />;
  return <Layout />;
}

/** Telas que dependem de estar dentro de uma fábrica. O administrador fora de uma fábrica vai para Empresas. */
function DaFabrica({ children, permissao }: { children: React.ReactNode; permissao?: string }) {
  const { perfil, pode } = useSessao();
  if (!perfil?.empresa) return <Navigate to="/admin" replace />;
  if (permissao && !pode(permissao)) return <Navigate to="/" replace />;
  return <>{children}</>;
}

function SoAdmin({ children }: { children: React.ReactNode }) {
  const { perfil } = useSessao();
  return perfil?.usuario.superadmin ? <>{children}</> : <Navigate to="/" replace />;
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <SessaoProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/cadastro" element={<Cadastro />} />
          <Route path="/definir-senha" element={<DefinirSenha />} />
          <Route element={<Protegido />}>
            <Route index element={<DaFabrica><Painel /></DaFabrica>} />
            <Route path="orcamentos" element={<DaFabrica><Orcamentos /></DaFabrica>} />
            <Route path="orcamentos/novo" element={<DaFabrica permissao="orcamentos.editar"><NovoOrcamento /></DaFabrica>} />
            <Route path="orcamentos/rapido" element={<DaFabrica permissao="orcamentos.editar"><OrcamentoRapido /></DaFabrica>} />
            <Route path="orcamentos/:id" element={<DaFabrica><OrcamentoDetalhe /></DaFabrica>} />
            <Route path="atividade" element={<DaFabrica permissao="config.editar"><Atividade /></DaFabrica>} />
            <Route path="clientes" element={<DaFabrica><Clientes /></DaFabrica>} />
            <Route path="clientes/:id" element={<DaFabrica><ClienteDetalhe /></DaFabrica>} />
            <Route path="orcamentos/:id/editar" element={<DaFabrica permissao="orcamentos.editar"><EditarOrcamento /></DaFabrica>} />
            <Route path="orcamentos/:id/emitir" element={<DaFabrica permissao="projetos.emitir"><EmitirProjeto /></DaFabrica>} />
            <Route path="projetos" element={<DaFabrica><Projetos /></DaFabrica>} />
            <Route path="projetos/:id" element={<DaFabrica><ProjetoDetalhe /></DaFabrica>} />
            <Route path="logistica" element={<DaFabrica><Logistica /></DaFabrica>} />
            <Route path="logistica/nova" element={<DaFabrica permissao="logistica.editar"><EntregaForm /></DaFabrica>} />
            <Route path="logistica/frota" element={<DaFabrica><Frota /></DaFabrica>} />
            <Route path="logistica/:id" element={<DaFabrica><EntregaDetalhe /></DaFabrica>} />
            <Route path="logistica/:id/editar" element={<DaFabrica permissao="logistica.editar"><EntregaForm /></DaFabrica>} />
            <Route path="sistemas" element={<DaFabrica><Sistemas /></DaFabrica>} />
            <Route path="configuracoes" element={<DaFabrica><Configuracoes /></DaFabrica>} />
            <Route path="usuarios" element={<DaFabrica permissao="usuarios.gerenciar"><Usuarios /></DaFabrica>} />
            <Route path="assinatura" element={<DaFabrica permissao="assinatura.gerenciar"><Assinatura /></DaFabrica>} />
            <Route path="conta" element={<Conta />} />
            <Route path="admin" element={<SoAdmin><Empresas /></SoAdmin>} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </SessaoProvider>
  </React.StrictMode>,
);
