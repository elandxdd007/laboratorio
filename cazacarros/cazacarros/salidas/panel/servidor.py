"""
Panel web local de cazacarros.

Solo escucha en 127.0.0.1 (nadie de afuera lo ve), rechaza pedidos con otro Host (evita "DNS rebinding"),
limita el tamaño de lo que se le manda y valida cada formulario. La página nunca mete datos de anuncios con
innerHTML: todo va con textContent.

Rutas:
    GET  /                        la página
    GET  /api/resumen             parámetros de búsqueda y canales de alerta configurados (sin secretos)
    GET  /api/anuncios?...        lista ordenada por puntaje; filtros: puntaje_min, precio_max, ganancia_min,
                                  fuente, ocultar_descartados=1, manual=1, mostrar_vencidos=1
    GET  /api/anuncio?clave=...   detalle + historial de precios
    GET  /api/transacciones       compras/ventas reales y ganancia real vs estimada
    POST /api/manual              {"texto": "...", "url": "..."} -> evalúa y guarda
    POST /api/transaccion         {"clave", "tipo", "monto", "fecha", "notas"} (con una venta devuelve el aviso de Texas)
    POST /api/limpiar-demo        {"confirmar": true} -> borra los anuncios de la fuente "demo"
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import threading
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .. import avisos, filas

PAGINA = Path(__file__).with_name("pagina.html")
PUERTO = 8766
MAX_CUERPO = 64 * 1024          # 64 KB alcanza para pegar el texto de cualquier anuncio
MAX_TEXTO = 20_000
TIPOS_TRANSACCION = ("compra", "reparacion", "otro", "venta")   # los mismos que acepta db.Base
_RE_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ErrorPedido(Exception):
    def __init__(self, codigo: int, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


class Contexto:
    """Lo que el panel necesita: config, secretos y cómo abrir la base y evaluar un texto.

    `abrir_base()` se llama en cada pedido (SQLite no comparte conexiones entre hilos).
    `evaluar_texto(texto, url, base)` devuelve (anuncio, evaluacion).
    """

    def __init__(self, config: dict, secretos: dict, abrir_base, evaluar_texto=None, cerrar_base=None):
        self.config = config or {}
        self.secretos = secretos or {}
        self.abrir_base = abrir_base
        self.cerrar_base = cerrar_base or (lambda b: None)
        self.evaluar_texto = evaluar_texto
        self.lock = threading.Lock()

    def con_base(self, funcion):
        with self.lock:
            base = self.abrir_base()
            try:
                return funcion(base)
            finally:
                self.cerrar_base(base)


def contexto_real(config: dict, secretos: dict, enriquecer: bool = True) -> Contexto:
    from .. import flujo

    def evaluar(texto, url, base, subasta=None, comparables=None):
        return flujo.evaluar_texto(texto, url, config, secretos, base, enriquecer=enriquecer, subasta=subasta,
                                   comparables=comparables)

    return Contexto(config, secretos, lambda: flujo.abrir_base(config), evaluar, flujo.cerrar_base)


# ----------------------------------------------------------------------------- página

def _pagina_y_csp() -> tuple[bytes, str]:
    html = PAGINA.read_text(encoding="utf-8")
    hashes = []
    for m in re.finditer(r"<script>(.*?)</script>", html, re.S):
        h = base64.b64encode(hashlib.sha256(m.group(1).encode("utf-8")).digest()).decode()
        hashes.append(f"'sha256-{h}'")
    csp = ("default-src 'none'; "
           f"script-src {' '.join(hashes) or chr(39) + 'none' + chr(39)}; "
           "style-src 'unsafe-inline'; img-src https: data:; connect-src 'self'; "
           "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
    return html.encode("utf-8"), csp


# ----------------------------------------------------------------------------- lógica de cada ruta

def _filas(base) -> list[dict]:
    try:
        crudas = base.listar(orden="puntaje", filtros={})
    except TypeError:
        crudas = base.listar()
    salida = [filas.normalizar_fila(f) for f in crudas]
    politica = getattr(base, "politica", None)
    for f in salida:  # "completo", "solo_evaluacion" (Marketcheck) o "6h" (eBay): la página lo explica
        f["politica"] = politica(f["anuncio"].get("fuente")) if callable(politica) else "completo"
    return salida


def api_resumen(ctx: Contexto) -> dict:
    from ..alertas import canales_configurados
    c = ctx.config
    anio = date.today().year
    ventas = ctx.con_base(lambda b: avisos.ventas_del_anio(b, anio))
    return {
        "zip": c.get("zip"), "radio_millas": c.get("radio_millas"), "precio_max": c.get("precio_max"),
        "reparacion_max": c.get("reparacion_max"), "ganancia_min": c.get("ganancia_min"),
        "puntaje_alerta_min": c.get("puntaje_alerta_min"), "carrocerias": c.get("carrocerias"),
        "canales": canales_configurados(ctx.secretos),
        "ventas_max_sin_licencia": c.get("ventas_max_sin_licencia", 4),
        "ventas_anio": ventas,
        "aviso_ventas": avisos.aviso_ventas(ventas, anio),
        "aviso_recalls": {"texto": avisos.TEXTO_RECALLS, "enlace": avisos.ENLACE_RECALLS},
    }


def api_anuncios(ctx: Contexto, params: dict) -> dict:
    todas = ctx.con_base(_filas)
    elegidas = filas.filtrar(todas, params)
    fuentes = sorted({str(f["anuncio"].get("fuente") or "") for f in todas} - {""})
    for f in elegidas:  # la lista no necesita el texto completo
        f["anuncio"]["texto"] = (f["anuncio"].get("texto") or "")[:400]
        f["anuncio"].pop("datos_extra", None)
    return {"total": len(todas), "mostrados": len(elegidas), "fuentes": fuentes, "anuncios": elegidas,
            "demo": sum(1 for f in todas if f["anuncio"].get("fuente") == "demo"),
            "vencidos": sum(1 for f in todas if f.get("vencido"))}


def api_anuncio(ctx: Contexto, clave: str) -> dict:
    if not clave or len(clave) > 300:
        raise ErrorPedido(400, "Falta la clave del anuncio")

    def leer(base):
        for f in _filas(base):
            if f["clave"] == clave:
                try:
                    f["historial"] = filas.normalizar_historial(base.historial_precios(clave))
                except Exception:  # noqa: BLE001
                    f["historial"] = []
                return f
        return None

    fila = ctx.con_base(leer)
    if fila is None:
        raise ErrorPedido(404, "No existe ese anuncio")
    return fila


def api_transacciones(ctx: Contexto) -> dict:
    def leer(base):
        trans = [filas.normalizar_transaccion(t) for t in (base.transacciones() or [])]
        estimadas = {f["clave"]: (f.get("evaluacion") or {}).get("ganancia") for f in _filas(base)}
        titulos = {f["clave"]: f["anuncio"].get("titulo") or "" for f in _filas(base)}
        return trans, estimadas, titulos

    trans, estimadas, titulos = ctx.con_base(leer)
    resumen = filas.resumen_transacciones(trans, estimadas)
    for r in resumen:
        r["titulo"] = titulos.get(r["clave"], "")
    return {"transacciones": sorted(trans, key=lambda t: t["fecha"], reverse=True), "resumen": resumen}


def validar_manual(datos: dict) -> tuple[str, str | None]:
    texto = datos.get("texto") or ""
    url = (datos.get("url") or "").strip() or None
    if not isinstance(texto, str) or (url is not None and not isinstance(url, str)):
        raise ErrorPedido(400, "Formato inválido")
    texto = texto.strip()
    if not texto and not url:
        raise ErrorPedido(400, "Pegá el texto del anuncio o el enlace")
    if len(texto) > MAX_TEXTO:
        raise ErrorPedido(413, f"El texto es muy largo (máximo {MAX_TEXTO:,} caracteres)")
    if url is not None and (len(url) > 2000 or not url.lower().startswith(("http://", "https://"))):
        raise ErrorPedido(400, "El enlace tiene que empezar con http:// o https://")
    return texto, url


_RE_PRECIO = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?")
TIPOS_SUBASTA = ("copart", "iaa", "gobierno", "otra")
MAX_COMPARABLES = 30


def _precio(valor, nombre: str) -> float | None:
    if valor in (None, ""):
        return None
    if isinstance(valor, bool):
        raise ErrorPedido(400, f"{nombre}: número inválido")
    try:
        p = float(str(valor).replace("$", "").replace(",", "").strip())
    except ValueError:
        raise ErrorPedido(400, f"{nombre}: número inválido") from None
    if not (0 <= p <= 1_000_000):
        raise ErrorPedido(400, f"{nombre}: tiene que estar entre 0 y 1.000.000")
    return p


def leer_comparables(valor) -> list[float]:
    """"3500, 4200, 3900" o "$3,500 $4,200" o [3500, 4200] -> [3500.0, 4200.0]."""
    if valor in (None, "", []):
        return []
    if isinstance(valor, (list, tuple)):
        crudos = list(valor)
    elif isinstance(valor, str):
        if len(valor) > 2000:
            raise ErrorPedido(400, "Comparables: demasiado texto")
        crudos = [m.group(1) for m in _RE_PRECIO.finditer(valor)]
    else:
        raise ErrorPedido(400, "Comparables: formato inválido")
    if len(crudos) > MAX_COMPARABLES:
        raise ErrorPedido(400, f"Comparables: máximo {MAX_COMPARABLES}")
    precios = []
    for c in crudos:
        p = _precio(c, "Comparables")
        if p is None or not (100 <= p <= 200_000):
            raise ErrorPedido(400, "Comparables: cada precio tiene que estar entre $100 y $200,000")
        precios.append(p)
    return precios


def validar_opciones_manual(datos: dict) -> dict:
    """Subasta (tipo y puja) y comparables o valor de mercado cargados a mano."""
    opciones: dict = {"subasta": None, "comparables": None}
    if datos.get("es_subasta") in (True, "1", "on", "true"):
        tipo = datos.get("tipo_subasta") or "otra"
        if tipo not in TIPOS_SUBASTA:
            raise ErrorPedido(400, "Tipo de subasta inválido: copart, iaa, gobierno u otra")
        opciones["subasta"] = {"tipo": tipo, "puja": _precio(datos.get("puja"), "Puja actual")}
    comparables = leer_comparables(datos.get("comparables"))
    valor = _precio(datos.get("valor"), "Valor de mercado")
    if valor is not None:
        if not (100 <= valor <= 200_000):
            raise ErrorPedido(400, "Valor de mercado: entre $100 y $200,000")
        comparables.append(valor)
    opciones["comparables"] = comparables or None
    return opciones


def api_manual(ctx: Contexto, datos: dict) -> dict:
    texto, url = validar_manual(datos)
    opciones = validar_opciones_manual(datos)
    if ctx.evaluar_texto is None:
        raise ErrorPedido(503, "El modo manual no está disponible")

    def hacer(base):
        try:
            anuncio, ev = ctx.evaluar_texto(texto, url, base, **opciones)
        except ValueError as e:  # desde_texto avisa así cuando no puede leer el anuncio
            raise ErrorPedido(400, str(e)[:300]) from None
        fila = filas.normalizar_fila((anuncio, ev))
        try:
            fila["historial"] = filas.normalizar_historial(base.historial_precios(fila["clave"]))
        except Exception:  # noqa: BLE001
            fila["historial"] = []
        return fila

    return ctx.con_base(hacer)


def validar_transaccion(datos: dict) -> dict:
    clave = datos.get("clave")
    tipo = datos.get("tipo")
    monto = datos.get("monto")
    fecha = datos.get("fecha") or date.today().isoformat()
    notas = datos.get("notas") or ""
    if not isinstance(clave, str) or not clave.strip() or len(clave) > 300:
        raise ErrorPedido(400, "Elegí el carro (clave)")
    if tipo not in TIPOS_TRANSACCION:
        raise ErrorPedido(400, "Tipo inválido: compra, reparacion, otro o venta")
    if isinstance(monto, bool):
        raise ErrorPedido(400, "Monto inválido")
    try:
        monto = float(monto)
    except (TypeError, ValueError):
        raise ErrorPedido(400, "Monto inválido") from None
    if not (0 <= monto <= 1_000_000):
        raise ErrorPedido(400, "El monto tiene que estar entre 0 y 1.000.000")
    if not isinstance(fecha, str) or not _RE_FECHA.match(fecha):
        raise ErrorPedido(400, "Fecha inválida (AAAA-MM-DD)")
    try:
        date.fromisoformat(fecha)
    except ValueError:
        raise ErrorPedido(400, "Fecha inválida (AAAA-MM-DD)") from None
    if not isinstance(notas, str) or len(notas) > 500:
        raise ErrorPedido(400, "Notas inválidas (máximo 500 caracteres)")
    return {"clave": clave.strip(), "tipo": tipo, "monto": monto, "fecha": fecha, "notas": notas.strip()}


def api_transaccion(ctx: Contexto, datos: dict) -> dict:
    t = validar_transaccion(datos)
    anio = int(t["fecha"][:4])

    def hacer(base):
        base.registrar_transaccion(t["clave"], t["tipo"], t["monto"], t["fecha"], t["notas"])
        return avisos.ventas_del_anio(base, anio) if t["tipo"] == "venta" else None

    ventas = ctx.con_base(hacer)
    return {"ok": True, "transaccion": t, "aviso": avisos.aviso_ventas(ventas, anio)}


def api_limpiar_demo(ctx: Contexto, datos: dict) -> dict:
    if datos.get("confirmar") is not True:
        raise ErrorPedido(400, "Falta confirmar (confirmar: true)")

    def hacer(base):
        if not callable(getattr(base, "borrar_fuente", None)):
            raise ErrorPedido(501, "Esta base no sabe borrar por fuente")
        from .. import flujo
        return flujo.limpiar_demo(base)

    return {"ok": True, "borrados": ctx.con_base(hacer)}


# ----------------------------------------------------------------------------- HTTP

def crear_manejador(ctx: Contexto, puerto_ref: list[int]):
    pagina_cache: dict = {}

    class Manejador(BaseHTTPRequestHandler):
        server_version = "cazacarros"
        sys_version = ""

        def _enviar(self, codigo: int, tipo: str, cuerpo: bytes, csp: str | None = None):
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", csp or "default-src 'none'; frame-ancestors 'none'")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(cuerpo)

        def _json(self, codigo: int, datos):
            self._enviar(codigo, "application/json; charset=utf-8",
                         json.dumps(datos, ensure_ascii=False).encode("utf-8"))

        def _error(self, codigo: int, mensaje: str):
            self._json(codigo, {"error": mensaje})

        def _host_valido(self) -> bool:
            host = (self.headers.get("Host") or "").lower()
            p = puerto_ref[0]
            return host in (f"127.0.0.1:{p}", f"localhost:{p}")

        def _origen_valido(self) -> bool:
            origen = self.headers.get("Origin")
            if origen is None:
                return True  # pedidos desde la consola o las pruebas
            p = puerto_ref[0]
            return origen.lower() in (f"http://127.0.0.1:{p}", f"http://localhost:{p}")

        def do_GET(self):  # noqa: N802
            if not self._host_valido():
                return self._error(403, "Solo se puede abrir desde esta PC")
            partes = urlsplit(self.path)
            params = {k: v[-1] for k, v in parse_qs(partes.query).items()}
            try:
                if partes.path in ("/", "/index.html"):
                    if "html" not in pagina_cache:
                        pagina_cache["html"], pagina_cache["csp"] = _pagina_y_csp()
                    return self._enviar(200, "text/html; charset=utf-8", pagina_cache["html"], pagina_cache["csp"])
                if partes.path == "/api/resumen":
                    return self._json(200, api_resumen(ctx))
                if partes.path == "/api/anuncios":
                    return self._json(200, api_anuncios(ctx, params))
                if partes.path == "/api/anuncio":
                    return self._json(200, api_anuncio(ctx, params.get("clave", "")))
                if partes.path == "/api/transacciones":
                    return self._json(200, api_transacciones(ctx))
                return self._error(404, "No existe")
            except ErrorPedido as e:
                return self._error(e.codigo, e.mensaje)
            except Exception as e:  # noqa: BLE001
                return self._error(500, f"Error interno: {type(e).__name__}")

        def do_HEAD(self):  # noqa: N802
            return self.do_GET()

        def do_POST(self):  # noqa: N802
            if not self._host_valido() or not self._origen_valido():
                self.close_connection = True
                self._descartar(self._largo())
                return self._error(403, "Solo se puede usar desde esta PC")
            largo = self._largo()
            tipo = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if tipo != "application/json":
                self.close_connection = True
                self._descartar(largo)
                return self._error(415, "Mandá JSON (Content-Type: application/json)")
            if largo < 0:
                return self._error(411, "Falta Content-Length")
            if largo > MAX_CUERPO:
                self.close_connection = True
                self._descartar(largo)
                return self._error(413, f"Demasiado grande (máximo {MAX_CUERPO // 1024} KB)")
            try:
                datos = json.loads(self.rfile.read(largo).decode("utf-8") or "{}")
            except (UnicodeDecodeError, ValueError):
                return self._error(400, "JSON inválido")
            if not isinstance(datos, dict):
                return self._error(400, "JSON inválido")
            ruta = urlsplit(self.path).path
            try:
                if ruta == "/api/manual":
                    return self._json(200, api_manual(ctx, datos))
                if ruta == "/api/transaccion":
                    return self._json(200, api_transaccion(ctx, datos))
                if ruta == "/api/limpiar-demo":
                    return self._json(200, api_limpiar_demo(ctx, datos))
                return self._error(404, "No existe")
            except ErrorPedido as e:
                return self._error(e.codigo, e.mensaje)
            except Exception as e:  # noqa: BLE001
                return self._error(500, f"No se pudo procesar: {type(e).__name__}")

        def _largo(self) -> int:
            try:
                return int(self.headers.get("Content-Length") or "-1")
            except ValueError:
                return -1

        def _descartar(self, largo: int) -> None:
            """Lee y tira hasta 1 MB del cuerpo rechazado, así el navegador recibe el 413 en vez de un corte."""
            restante = min(max(largo, 0), 1024 * 1024)
            try:
                self.connection.settimeout(5)
                while restante > 0:
                    trozo = self.rfile.read(min(65536, restante))
                    if not trozo:
                        break
                    restante -= len(trozo)
            except OSError:
                pass

        def log_message(self, *args):  # sin ruido en la consola
            pass

    return Manejador


def crear_servidor(ctx: Contexto, puerto: int = PUERTO) -> ThreadingHTTPServer:
    puerto_ref = [puerto]
    srv = ThreadingHTTPServer(("127.0.0.1", puerto), crear_manejador(ctx, puerto_ref))
    puerto_ref[0] = srv.server_address[1]  # por si se pidió el puerto 0 (libre)
    srv.daemon_threads = True
    return srv


def correr(ctx: Contexto, puerto: int = PUERTO, abrir: bool = True, decir=print) -> int:
    try:
        srv = crear_servidor(ctx, puerto)
    except OSError:
        decir(f"El puerto {puerto} está ocupado. ¿Ya está abierto el panel? Probá con --puerto 8800")
        return 1
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    decir(f"Panel de cazacarros en {url}")
    decir("Para cerrarlo, cerrá esta ventana o apretá Ctrl+C.")
    if abrir:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0
