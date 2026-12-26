"""
Servidor local del Panel de salud.

Abre una página en tu navegador que se actualiza sola cada 2 segundos.
Solo escucha en tu propia PC (127.0.0.1): nadie de afuera puede verla.

Uso:
    python -m panel.servidor              (abre el navegador solo)
    python -m panel.servidor --puerto 8800 --no-abrir
"""
from __future__ import annotations

import argparse
import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .datos import Recolector

PAGINA = Path(__file__).with_name("pagina.html")


class _Estado:
    """Un solo recolector compartido; el lock evita lecturas cruzadas entre pedidos."""
    def __init__(self):
        self.recolector = Recolector()
        self.lock = threading.Lock()

    def foto(self) -> dict:
        with self.lock:
            return self.recolector.recolectar()


def crear_manejador(estado: _Estado):
    class Manejador(BaseHTTPRequestHandler):
        def _enviar(self, codigo: int, tipo: str, cuerpo: bytes):
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def do_GET(self):  # noqa: N802 (nombre que pide http.server)
            if self.path in ("/", "/index.html"):
                self._enviar(200, "text/html; charset=utf-8", PAGINA.read_bytes())
            elif self.path == "/api/estado":
                cuerpo = json.dumps(estado.foto(), ensure_ascii=False).encode("utf-8")
                self._enviar(200, "application/json; charset=utf-8", cuerpo)
            else:
                self._enviar(404, "text/plain; charset=utf-8", "No existe".encode("utf-8"))

        def log_message(self, *args):  # sin ruido en la consola
            pass

    return Manejador


def crear_servidor(puerto: int = 8765) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", puerto), crear_manejador(_Estado()))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Panel de salud de la PC en el navegador")
    ap.add_argument("--puerto", type=int, default=8765)
    ap.add_argument("--no-abrir", action="store_true", help="No abrir el navegador automáticamente")
    a = ap.parse_args(argv)

    try:
        srv = crear_servidor(a.puerto)
    except OSError:
        print(f"El puerto {a.puerto} está ocupado. Probá con --puerto 8800")
        return 1
    url = f"http://127.0.0.1:{a.puerto}/"
    print(f"Panel de salud corriendo en {url}")
    print("Para cerrarlo, cerrá esta ventana o apretá Ctrl+C.")
    if not a.no_abrir:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
