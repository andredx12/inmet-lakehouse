import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import fonte

CONTEUDO = bytes(range(256)) * 4000


class ServidorQueCai(BaseHTTPRequestHandler):
    """Imito o INMET: prometo o arquivo inteiro e corto a conexão no meio."""

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Length", str(len(CONTEUDO)))
        self.end_headers()

    def do_GET(self):
        inicio = int(self.headers["Range"].split("=")[1].rstrip("-"))
        self.server.pedidos.append(inicio)
        self.send_response(206)
        self.send_header("Content-Length", str(len(CONTEUDO) - inicio))
        self.end_headers()
        self.wfile.write(CONTEUDO[inicio:inicio + self.server.limite])

    def log_message(self, *args):
        pass


@pytest.fixture
def servidor(monkeypatch):
    http = HTTPServer(("127.0.0.1", 0), ServidorQueCai)
    http.pedidos, http.limite = [], 400_000
    threading.Thread(target=http.serve_forever, daemon=True).start()
    monkeypatch.setattr(fonte, "URL", f"http://127.0.0.1:{http.server_port}/{{ano}}.zip")
    monkeypatch.setattr(fonte.time, "sleep", lambda s: None)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    yield http
    http.shutdown()


def test_continua_de_onde_a_conexao_caiu(servidor, tmp_path):
    destino = fonte.baixar(2020, tmp_path / "2020.zip")
    assert destino.read_bytes() == CONTEUDO
    assert len(servidor.pedidos) > 1 and servidor.pedidos[1] > 0


def test_desiste_depois_de_muitas_tentativas(servidor, tmp_path):
    servidor.limite = 0
    with pytest.raises(ConnectionError):
        fonte.baixar(2020, tmp_path / "2020.zip", tentativas=3)
