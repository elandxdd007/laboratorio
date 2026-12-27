"""Apoyo para las pruebas de los conectores (Cris 3): fixtures, red falsa y Anuncio provisorio.

Ninguna prueba sale a internet: `RedFalsa` reemplaza urllib.request.urlopen y falla si alguien pide una URL
que la prueba no preparó.
"""
from __future__ import annotations

import io
import json
import os
import sys
import types
import urllib.error
import urllib.parse
from dataclasses import dataclass, field
from unittest import mock

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
FIXTURES = os.path.join(AQUI, "fixtures")
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)


def asegurar_modelos() -> None:
    """Si cazacarros/modelos.py (de Cris 2) todavía no existe, registra una copia mínima SOLO en memoria."""
    try:
        import cazacarros.modelos  # noqa: F401
        return
    except ImportError:
        pass

    @dataclass
    class Anuncio:
        fuente: str
        id_fuente: str
        url: str | None
        titulo: str
        texto: str
        precio: float | None
        anio: int | None
        marca: str | None
        modelo: str | None
        version: str | None
        millaje: int | None
        transmision: str | None
        carroceria: str | None
        vin: str | None
        zip: str | None
        distancia_millas: float | None
        dias_publicado: int | None
        fotos: list = field(default_factory=list)
        vendedor: str | None = None
        estado_titulo: str | None = None
        es_subasta: bool = False
        fecha_visto: str = ""
        datos_extra: dict = field(default_factory=dict)

        @property
        def clave(self) -> str:
            return f"{self.fuente}:{self.id_fuente}"

    modulo = types.ModuleType("cazacarros.modelos")
    modulo.Anuncio = Anuncio
    modulo.__provisorio__ = True
    sys.modules["cazacarros.modelos"] = modulo


def fixture(nombre: str):
    with open(os.path.join(FIXTURES, nombre), encoding="utf-8") as f:
        return json.load(f)


class _Resp(io.BytesIO):
    def __init__(self, cuerpo: bytes, status: int = 200):
        super().__init__(cuerpo)
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class RedFalsa:
    """Uso: with RedFalsa({"vpic.nhtsa.dot.gov": datos, "...": Exception/HTTP code}) as red: ...

    Cada valor puede ser: dict/list (se devuelve como JSON), bytes, un int (código HTTP de error),
    una excepción, o una lista de esos (se consumen en orden, para probar reintentos).
    """

    def __init__(self, mapa: dict):
        self.mapa = {k: (list(v) if k.startswith("SEQ:") else v) for k, v in mapa.items()}
        self.pedidos: list = []
        self._parche = mock.patch("urllib.request.urlopen", side_effect=self._abrir)

    def _abrir(self, req, timeout=None):
        url = req.full_url if hasattr(req, "full_url") else str(req)
        self.pedidos.append(req)
        for clave, valor in self.mapa.items():
            patron = clave[4:] if clave.startswith("SEQ:") else clave
            if patron in url:
                if clave.startswith("SEQ:"):
                    if not valor:
                        raise AssertionError(f"Se pidió {url} más veces de las preparadas")
                    valor = valor.pop(0)
                return self._responder(url, valor)
        raise AssertionError(f"La prueba intentó salir a la red: {url}")

    @staticmethod
    def _responder(url, valor):
        if isinstance(valor, BaseException):
            raise valor
        if isinstance(valor, int):
            raise urllib.error.HTTPError(url, valor, "error de prueba", {}, io.BytesIO(b'{"error":"x"}'))
        if isinstance(valor, bytes):
            return _Resp(valor)
        return _Resp(json.dumps(valor).encode("utf-8"))

    def __enter__(self):
        from cazacarros.fuentes import _red
        self._pausa, self._dormir = _red.PAUSA_SEGUNDOS, _red._dormir
        _red.PAUSA_SEGUNDOS = 0
        _red._dormir = lambda s: None
        self._parche.start()
        return self

    def __exit__(self, *a):
        from cazacarros.fuentes import _red
        self._parche.stop()
        _red.PAUSA_SEGUNDOS, _red._dormir = self._pausa, self._dormir

    def urls(self) -> list[str]:
        return [urllib.parse.unquote(getattr(r, "full_url", str(r))) for r in self.pedidos]


CONFIG = {
    "zip": "77001", "radio_millas": 50, "precio_max": 2500, "reparacion_max": 600, "ganancia_min": 800,
    "carrocerias": ["sedan", "cupe", "hatchback"], "db": "",
}
