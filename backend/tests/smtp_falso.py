"""Servidor SMTP de mentira, numa thread, para testar o envio de verdade (sem TLS) e guardar o que chegou."""

import base64
import socket
import socketserver
import threading
from email import message_from_bytes, policy


class _Tratador(socketserver.StreamRequestHandler):
    def _responde(self, linha: str) -> None:
        self.wfile.write((linha + "\r\n").encode())

    def handle(self) -> None:
        srv = self.server
        self._responde("220 smtp falso")
        dados, remetente, destinos = None, None, []
        while True:
            bruta = self.rfile.readline()
            if not bruta:
                return
            if dados is not None:  # corpo do DATA até a linha com um ponto
                if bruta in (b".\r\n", b".\n"):
                    srv.recebidos.append({"de": remetente, "para": destinos, "mensagem": message_from_bytes(
                        b"".join(dados), policy=policy.default), "login": srv.login_atual})
                    dados, destinos = None, []
                    self._responde("250 ok")
                else:
                    dados.append(bruta[1:] if bruta.startswith(b"..") else bruta)
                continue
            comando = bruta.decode().strip()
            verbo = comando.split(" ", 1)[0].upper()
            if verbo == "EHLO":
                self._responde("250-smtp falso")
                self._responde("250 AUTH PLAIN LOGIN")
            elif verbo == "AUTH":
                partes = comando.split()
                if partes[1].upper() == "PLAIN" and len(partes) == 3:
                    _, usuario, senha = base64.b64decode(partes[2]).decode().split("\0")
                    srv.login_atual = (usuario, senha)
                self._responde("235 autenticado")
            elif verbo == "MAIL":
                remetente = comando.split(":", 1)[1].strip(" <>")
                self._responde("250 ok")
            elif verbo == "RCPT":
                destinos.append(comando.split(":", 1)[1].strip(" <>"))
                self._responde("250 ok")
            elif verbo == "DATA":
                dados = []
                self._responde("354 manda")
            elif verbo == "QUIT":
                self._responde("221 tchau")
                return
            else:
                self._responde("250 ok")


class SmtpFalso(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Tratador)
        self.recebidos: list[dict] = []
        self.login_atual = None
        self.porta = self.server_address[1]
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def fechar(self) -> None:
        self.shutdown()
        self.server_close()


def porta_fechada() -> int:
    """Uma porta local sem ninguém escutando (para simular servidor fora do ar)."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
