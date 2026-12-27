"""Red compartida por los conectores: urllib con timeout, un reintento, User-Agent honesto y pausa entre llamadas.

Reglas:
- Solo APIs oficiales. Nada de scraping.
- Las claves nunca se imprimen: todo mensaje de error pasa por `ocultar()`.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "cazacarros/0.1 (uso personal)"
TIMEOUT = 15            # segundos por llamada
PAUSA_SEGUNDOS = 1.0    # pausa mínima entre llamadas al mismo host (las pruebas la ponen en 0)
ESPERA_REINTENTO = 2.0  # espera antes del único reintento
CODIGOS_REINTENTABLES = {429, 500, 502, 503, 504}

_ultima_llamada: dict[str, float] = {}
_dormir = time.sleep    # se puede reemplazar en pruebas


class ErrorFuente(Exception):
    """Error de red o de la API, con el mensaje ya limpio de secretos."""

    def __init__(self, mensaje: str, codigo: int | None = None):
        super().__init__(mensaje)
        self.codigo = codigo


_PATRON_SECRETO_URL = re.compile(r"(?i)(api_key|apikey|access_token|token|client_secret|key)=([^&\s]+)")
_PATRON_BEARER = re.compile(r"(?i)(bearer|basic)\s+[A-Za-z0-9._~+/=-]+")


def ocultar(texto: str, secretos=()) -> str:
    """Reemplaza cualquier secreto conocido (y cosas con pinta de clave) por ***."""
    if not texto:
        return texto
    salida = str(texto)
    for s in secretos or ():
        if s and isinstance(s, str) and len(s) >= 4:
            salida = salida.replace(s, "***")
            salida = salida.replace(urllib.parse.quote(s, safe=""), "***")
    salida = _PATRON_SECRETO_URL.sub(lambda m: f"{m.group(1)}=***", salida)
    salida = _PATRON_BEARER.sub(lambda m: f"{m.group(1)} ***", salida)
    return salida


def armar_url(base: str, params: dict | None = None) -> str:
    if not params:
        return base
    limpios = {k: v for k, v in params.items() if v is not None and v != ""}
    return base + ("&" if "?" in base else "?") + urllib.parse.urlencode(limpios, doseq=True)


def _pausar(host: str) -> None:
    if PAUSA_SEGUNDOS <= 0:
        return
    ultima = _ultima_llamada.get(host)
    if ultima is not None:
        falta = PAUSA_SEGUNDOS - (time.monotonic() - ultima)
        if falta > 0:
            _dormir(falta)


def pedir(url: str, *, params: dict | None = None, headers: dict | None = None,
          datos: bytes | None = None, metodo: str | None = None, secretos=()) -> bytes:
    """Hace la llamada HTTP y devuelve el cuerpo. 1 reintento en errores de red o 429/5xx."""
    completa = armar_url(url, params)
    if urllib.parse.urlsplit(completa).scheme != "https":
        raise ErrorFuente("solo se permiten URLs https de las APIs oficiales")
    host = urllib.parse.urlsplit(completa).netloc
    cab = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    cab.update(headers or {})
    ultimo_error: ErrorFuente | None = None
    for intento in range(2):
        if intento:
            _dormir(ESPERA_REINTENTO)
        _pausar(host)
        req = urllib.request.Request(completa, data=datos, headers=cab, method=metodo)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # nosec B310: solo https, verificado arriba
                cuerpo = resp.read()
            _ultima_llamada[host] = time.monotonic()
            return cuerpo
        except urllib.error.HTTPError as e:
            _ultima_llamada[host] = time.monotonic()
            detalle = ""
            try:
                detalle = e.read().decode("utf-8", "replace")[:300]
            except Exception:
                pass
            finally:
                e.close()
            ruta = urllib.parse.urlsplit(completa).path
            ultimo_error = ErrorFuente(ocultar(f"HTTP {e.code} en {host}{ruta}: {detalle}", secretos), e.code)
            if e.code not in CODIGOS_REINTENTABLES:
                raise ultimo_error from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            _ultima_llamada[host] = time.monotonic()
            motivo = getattr(e, "reason", e)
            ultimo_error = ErrorFuente(ocultar(f"Sin respuesta de {host}: {motivo}", secretos))
    raise ultimo_error  # type: ignore[misc]


def pedir_json(url: str, **kw):
    cuerpo = pedir(url, **kw)
    try:
        return json.loads(cuerpo.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        host = urllib.parse.urlsplit(url).netloc
        raise ErrorFuente(f"Respuesta no es JSON válido de {host}: {e}") from None
