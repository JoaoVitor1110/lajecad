import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { lerToken } from "./lib/api";
import { Login } from "./pages/Login";
import { Painel } from "./pages/Painel";
import { Orcamentos } from "./pages/Orcamentos";
import { NovoOrcamento } from "./pages/NovoOrcamento";
import { OrcamentoDetalhe } from "./pages/OrcamentoDetalhe";
import { Sistemas } from "./pages/Sistemas";
import { Configuracoes } from "./pages/Configuracoes";
import "./styles.css";

function Protegido({ children }: { children: React.ReactNode }) {
  return lerToken() ? <>{children}</> : <Navigate to="/login" replace />;
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route
          element={
            <Protegido>
              <Layout />
            </Protegido>
          }
        >
          <Route index element={<Painel />} />
          <Route path="orcamentos" element={<Orcamentos />} />
          <Route path="orcamentos/novo" element={<NovoOrcamento />} />
          <Route path="orcamentos/:id" element={<OrcamentoDetalhe />} />
          <Route path="sistemas" element={<Sistemas />} />
          <Route path="configuracoes" element={<Configuracoes />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </React.StrictMode>,
);
