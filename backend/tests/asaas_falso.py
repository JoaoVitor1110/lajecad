"""Servidor HTTP que finge ser a API v3 do Asaas, para os testes não dependerem da rede nem de conta real."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class AsaasFalso:
    def __init__(self):
        self.pedidos: list[tuple[str, str, dict | None]] = []
        self.clientes: dict[str, dict] = {}
        self.assinaturas: dict[str, dict] = {}
        self.cobrancas: dict[str, dict] = {}  # id → cobrança (com "subscription")
        self.falhar: str | None = None  # caminho que deve responder erro (ex.: "/subscriptions")
        falso = self

        class Tratador(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def _responder(self, codigo: int, corpo: dict):
                dados = json.dumps(corpo).encode()
                self.send_response(codigo)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(dados)))
                self.end_headers()
                self.wfile.write(dados)

            def _tratar(self, metodo: str):
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = json.loads(self.rfile.read(tamanho)) if tamanho else None
                caminho = self.path.removeprefix("/v3")
                falso.pedidos.append((metodo, caminho, corpo))
                if self.headers.get("access_token") != "chave-de-teste":
                    return self._responder(401, {"errors": [{"code": "invalid_access_token", "description": "Chave inválida"}]})
                if falso.falhar and caminho.startswith(falso.falhar):
                    return self._responder(400, {"errors": [{"code": "invalid", "description": "CPF/CNPJ inválido"}]})
                self._responder(*falso.rota(metodo, caminho.split("?")[0], corpo))

            def do_GET(self):
                self._tratar("GET")

            def do_POST(self):
                self._tratar("POST")

            def do_DELETE(self):
                self._tratar("DELETE")

        self.servidor = ThreadingHTTPServer(("127.0.0.1", 0), Tratador)
        self.url = f"http://127.0.0.1:{self.servidor.server_port}/v3"
        threading.Thread(target=self.servidor.serve_forever, daemon=True).start()

    def rota(self, metodo: str, caminho: str, corpo: dict | None) -> tuple[int, dict]:
        partes = caminho.strip("/").split("/")
        if metodo == "POST" and partes == ["customers"]:
            cid = f"cus_{len(self.clientes) + 1:06d}"
            self.clientes[cid] = corpo
            return 200, {"id": cid, **corpo}
        if metodo == "POST" and partes == ["subscriptions"]:
            sid = f"sub_{len(self.assinaturas) + 1:06d}"
            self.assinaturas[sid] = {**corpo, "id": sid, "status": "ACTIVE"}
            self.nova_cobranca(sid, corpo["nextDueDate"], corpo["value"])
            return 200, self.assinaturas[sid]
        if partes[0] == "subscriptions" and len(partes) >= 2 and partes[1] in self.assinaturas:
            sid = partes[1]
            if metodo == "POST" and len(partes) == 2:
                self.assinaturas[sid].update({k: v for k, v in corpo.items() if k != "updatePendingPayments"})
                if corpo.get("updatePendingPayments"):
                    for c in self.cobrancas.values():
                        if c["subscription"] == sid and c["status"] == "PENDING":
                            c["value"] = corpo["value"]
                return 200, self.assinaturas[sid]
            if metodo == "DELETE":
                self.assinaturas[sid]["status"] = "DELETED"
                return 200, {"deleted": True, "id": sid}
            if metodo == "GET" and partes[2:] == ["payments"]:
                dados = [c for c in self.cobrancas.values() if c["subscription"] == sid]
                return 200, {"object": "list", "totalCount": len(dados), "data": dados}
        if metodo == "GET" and partes[0] == "payments" and len(partes) == 2 and partes[1] in self.cobrancas:
            return 200, self.cobrancas[partes[1]]
        return 404, {"errors": [{"code": "not_found", "description": "Não encontrado"}]}

    def nova_cobranca(self, assinatura: str, vencimento: str, valor: float, status: str = "PENDING") -> dict:
        pid = f"pay_{len(self.cobrancas) + 1:06d}"
        self.cobrancas[pid] = {"id": pid, "subscription": assinatura, "dueDate": vencimento, "value": valor,
                               "status": status, "billingType": "UNDEFINED",
                               "invoiceUrl": f"https://sandbox.asaas.com/i/{pid}"}
        return self.cobrancas[pid]

    def fechar(self):
        self.servidor.shutdown()
