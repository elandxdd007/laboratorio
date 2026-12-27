"""
Alertas de cazacarros por Discord (webhook) y Telegram (bot).

- Sin secretos cargados no manda nada y lo dice.
- Nunca imprime ni registra el webhook ni el token: todo mensaje pasa por `_limpiar`.
- Anti-spam: con un `RegistroAlertas` no se repite el aviso del mismo anuncio, salvo que haya bajado de precio.

Uso:
    from cazacarros.salidas.alertas import enviar, RegistroAlertas
    registro = RegistroAlertas("cazacarros.db")
    mensajes = enviar(anuncio, evaluacion, secretos, dry_run=False, registro=registro)
"""
from __future__ import annotations

import json
import logging
import re
import sqlite3
import urllib.error
import urllib.request
from datetime import datetime, timezone

log = logging.getLogger("cazacarros.alertas")

USER_AGENT = "cazacarros/0.1 uso personal"
TIMEOUT = 15
PREFIJOS_DISCORD = (
    "https://discord.com/api/webhooks/",
    "https://discordapp.com/api/webhooks/",
    "https://ptb.discord.com/api/webhooks/",
    "https://canary.discord.com/api/webhooks/",
)
TELEGRAM_API = "https://api.telegram.org"

_RE_WEBHOOK = re.compile(r"https://[\w.]*discord(?:app)?\.com/api/webhooks/\S+", re.I)
_RE_TOKEN_TG = re.compile(r"\b(?:bot)?\d{5,}:[A-Za-z0-9_-]{20,}")


# ----------------------------------------------------------------------------- utilidades

def _limpiar(texto: str, secretos: dict | None = None) -> str:
    """Tapa cualquier secreto (valores exactos y formas conocidas de webhook/token)."""
    s = str(texto)
    for v in (secretos or {}).values():
        if isinstance(v, str) and len(v) >= 4:
            s = s.replace(v, "***")
    s = _RE_WEBHOOK.sub("***", s)
    s = _RE_TOKEN_TG.sub("***", s)
    return s


def _get(obj, nombre, defecto=None):
    if obj is None:
        return defecto
    if isinstance(obj, dict):
        return obj.get(nombre, defecto)
    return getattr(obj, nombre, defecto)


def _dinero(x) -> str:
    if x is None:
        return "—"
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "—"
    signo = "-" if x < 0 else ""
    return f"{signo}${abs(x):,.0f}"


def _es_http(url) -> bool:
    return isinstance(url, str) and url.lower().startswith(("https://", "http://"))


def _clave(anuncio) -> str:
    c = _get(anuncio, "clave")
    if c:
        return str(c)
    return f"{_get(anuncio, 'fuente', '?')}:{_get(anuncio, 'id_fuente', '?')}"


def titulo_de(anuncio) -> str:
    t = (_get(anuncio, "titulo") or "").strip()
    if t:
        return t[:200]
    partes = [str(p) for p in (_get(anuncio, "anio"), _get(anuncio, "marca"), _get(anuncio, "modelo"),
                                 _get(anuncio, "version")) if p]
    return " ".join(partes) or "Carro sin título"


def _foto(anuncio) -> str | None:
    for f in _get(anuncio, "fotos") or []:
        if isinstance(f, str) and f.lower().startswith("https://"):
            return f
    return None


def canales_configurados(secretos: dict) -> dict:
    """{'discord': bool, 'telegram': bool} sin exponer valores."""
    s = secretos or {}
    return {
        "discord": bool(s.get("DISCORD_WEBHOOK_URL")),
        "telegram": bool(s.get("TELEGRAM_BOT_TOKEN") and s.get("TELEGRAM_CHAT_ID")),
    }


# ----------------------------------------------------------------------------- contenido

def resumen_texto(anuncio, ev) -> str:
    """Texto plano del aviso (Telegram y modo de prueba)."""
    lineas = [
        f"🚗 {titulo_de(anuncio)}",
        f"Precio: {_dinero(_get(anuncio, 'precio'))} · Ganancia estimada: {_dinero(_get(ev, 'ganancia'))}"
        f" · Puntaje: {_get(ev, 'puntaje', '—')}/100",
    ]
    oferta = _get(ev, "oferta_sugerida")
    if oferta is not None:
        etiqueta = "Pujá como máximo" if _get(anuncio, "es_subasta") else "Ofrecé hasta"
        lineas.append(f"{etiqueta}: {_dinero(oferta)}")
    datos = []
    if _get(anuncio, "millaje"):
        datos.append(f"{int(_get(anuncio, 'millaje')):,} millas")
    if _get(anuncio, "transmision"):
        datos.append(str(_get(anuncio, "transmision")))
    if _get(anuncio, "distancia_millas") is not None:
        datos.append(f"a {float(_get(anuncio, 'distancia_millas')):.0f} mi")
    if _get(anuncio, "fuente"):
        datos.append(str(_get(anuncio, "fuente")))
    if datos:
        lineas.append(" · ".join(datos))
    expl = (_get(ev, "explicacion") or "").strip()
    if expl:
        lineas.append("")
        lineas.append(expl)
    url = _get(anuncio, "url")
    if _es_http(url):
        lineas.append("")
        lineas.append(url)
    return "\n".join(lineas)


def _color(puntaje) -> int:
    try:
        p = int(puntaje)
    except (TypeError, ValueError):
        p = 0
    if p >= 80:
        return 0x3FB950
    if p >= 60:
        return 0xD29922
    return 0x8B949E


def carga_discord(anuncio, ev) -> dict:
    """JSON para el webhook de Discord (un embed)."""
    embed: dict = {
        "title": titulo_de(anuncio)[:256],
        "description": (_get(ev, "explicacion") or "")[:2000],
        "color": _color(_get(ev, "puntaje")),
        "fields": [
            {"name": "Precio", "value": _dinero(_get(anuncio, "precio")), "inline": True},
            {"name": "Ganancia estimada", "value": _dinero(_get(ev, "ganancia")), "inline": True},
            {"name": "Puntaje", "value": f"{_get(ev, 'puntaje', '—')}/100", "inline": True},
        ],
        "footer": {"text": f"cazacarros · {_get(anuncio, 'fuente', '')}"[:200]},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    oferta = _get(ev, "oferta_sugerida")
    if oferta is not None:
        embed["fields"].append({"name": "Puja máxima" if _get(anuncio, "es_subasta") else "Oferta sugerida",
                                "value": _dinero(oferta), "inline": True})
    if _get(anuncio, "millaje"):
        embed["fields"].append({"name": "Millaje", "value": f"{int(_get(anuncio, 'millaje')):,}", "inline": True})
    if _get(anuncio, "distancia_millas") is not None:
        embed["fields"].append({"name": "Distancia",
                                "value": f"{float(_get(anuncio, 'distancia_millas')):.0f} mi", "inline": True})
    url = _get(anuncio, "url")
    if _es_http(url):
        embed["url"] = url
    foto = _foto(anuncio)
    if foto:
        embed["image"] = {"url": foto}
    return {"username": "cazacarros", "embeds": [embed], "allowed_mentions": {"parse": []}}


# ----------------------------------------------------------------------------- red

def _post_json(url: str, datos: dict) -> int:
    cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=cuerpo, method="POST", headers={
        "Content-Type": "application/json; charset=utf-8",
        "User-Agent": USER_AGENT,
    })
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 (URL validada antes)
        r.read()
        return r.status


def _enviar_discord(anuncio, ev, secretos) -> str:
    url = secretos.get("DISCORD_WEBHOOK_URL", "")
    if not url.startswith(PREFIJOS_DISCORD):
        return "discord: el DISCORD_WEBHOOK_URL no parece un webhook de Discord (no se mandó)"
    estado = _post_json(url, carga_discord(anuncio, ev))
    return f"discord: enviado (HTTP {estado})"


def _enviar_telegram(anuncio, ev, secretos) -> str:
    token = secretos.get("TELEGRAM_BOT_TOKEN", "")
    chat = secretos.get("TELEGRAM_CHAT_ID", "")
    base = f"{TELEGRAM_API}/bot{token}"
    texto = resumen_texto(anuncio, ev)
    foto = _foto(anuncio)
    if foto:
        try:
            estado = _post_json(f"{base}/sendPhoto", {"chat_id": chat, "photo": foto, "caption": texto[:1024]})
            return f"telegram: enviado con foto (HTTP {estado})"
        except urllib.error.HTTPError as e:
            e.close()  # la foto puede no ser accesible para Telegram: va sin foto
    estado = _post_json(f"{base}/sendMessage", {"chat_id": chat, "text": texto[:4096],
                                                  "disable_web_page_preview": False})
    return f"telegram: enviado (HTTP {estado})"


# ----------------------------------------------------------------------------- anti-spam

class RegistroAlertas:
    """Recuerda qué anuncios ya se avisaron y a qué precio (tabla propia en la misma base SQLite).

    `politica(fuente)` (opcional, p. ej. `Base.politica`): para las fuentes "solo_evaluacion" (Marketcheck, cuyos
    términos no permiten guardar sus datos) se anota solo la clave y la fecha, sin precio; por eso esos anuncios
    no se reenvían cuando bajan de precio."""

    TABLA = "alertas_enviadas"

    def __init__(self, ruta_db: str = ":memory:", politica=None):
        self.politica = politica if callable(politica) else (lambda fuente: "completo")
        self.con = sqlite3.connect(str(ruta_db), check_same_thread=False)
        self.con.execute(
            f"CREATE TABLE IF NOT EXISTS {self.TABLA} ("
            " clave TEXT PRIMARY KEY, precio REAL, fecha TEXT NOT NULL, canales TEXT)"
        )
        self.con.commit()

    def ultimo(self, clave: str):
        fila = self.con.execute(f"SELECT precio, fecha FROM {self.TABLA} WHERE clave = ?", (clave,)).fetchone()
        return fila

    def debe_avisar(self, clave: str, precio) -> tuple[bool, str]:
        fila = self.ultimo(clave)
        if fila is None:
            return True, "nuevo"
        precio_ant = fila[0]
        if precio is not None and precio_ant is not None and float(precio) < float(precio_ant) - 0.5:
            return True, f"bajó de {_dinero(precio_ant)} a {_dinero(precio)}"
        return False, f"ya avisado el {str(fila[1])[:10]} a {_dinero(precio_ant)}"

    def guarda_precio(self, fuente) -> bool:
        try:
            return str(self.politica(fuente)).lower() != "solo_evaluacion"
        except Exception:  # noqa: BLE001 (ante la duda, no guardar el precio)
            return False

    def anotar(self, clave: str, precio, canales: list[str], fuente: str | None = None) -> None:
        if not self.guarda_precio(fuente if fuente is not None else clave.split(":", 1)[0]):
            precio = None
        self.con.execute(
            f"INSERT INTO {self.TABLA} (clave, precio, fecha, canales) VALUES (?, ?, ?, ?)"
            " ON CONFLICT(clave) DO UPDATE SET precio = excluded.precio, fecha = excluded.fecha,"
            " canales = excluded.canales",
            (clave, None if precio is None else float(precio), datetime.now().isoformat(timespec="seconds"),
             ",".join(canales)),
        )
        self.con.commit()

    def cerrar(self) -> None:
        self.con.close()


# ----------------------------------------------------------------------------- API pública

def enviar(anuncio, ev, secretos: dict, dry_run: bool = False, registro: RegistroAlertas | None = None) -> list[str]:
    """Manda el aviso por los canales configurados. Devuelve mensajes legibles (sin secretos)."""
    secretos = secretos or {}
    clave = _clave(anuncio)
    precio = _get(anuncio, "precio")
    mensajes: list[str] = []

    if registro is not None:
        avisar, motivo = registro.debe_avisar(clave, precio)
        if not avisar:
            mensajes.append(f"anti-spam: {clave} no se reenvía ({motivo})")
            log.info(mensajes[-1])
            return mensajes
        if motivo != "nuevo":
            mensajes.append(f"anti-spam: {clave} se reenvía porque {motivo}")

    canales = canales_configurados(secretos)
    if not any(canales.values()):
        mensajes.append("sin secretos: no se mandó nada (falta DISCORD_WEBHOOK_URL, o TELEGRAM_BOT_TOKEN y "
                        "TELEGRAM_CHAT_ID, en el .env)")
        log.info(mensajes[-1])
        return mensajes

    if dry_run:
        for canal, activo in canales.items():
            if activo:
                mensajes.append(f"{canal} (prueba, no se mandó): {titulo_de(anuncio)} · "
                                f"{_dinero(precio)} · ganancia {_dinero(_get(ev, 'ganancia'))}")
        for m in mensajes:
            log.info(m)
        return mensajes

    exitos: list[str] = []
    for canal, funcion in (("discord", _enviar_discord), ("telegram", _enviar_telegram)):
        if not canales[canal]:
            continue
        try:
            m = funcion(anuncio, ev, secretos)
            if " enviado" in m:
                exitos.append(canal)
        except urllib.error.HTTPError as e:
            m = f"{canal}: error HTTP {e.code}"
            e.close()
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            m = f"{canal}: no se pudo conectar ({type(e).__name__}: {getattr(e, 'reason', e)})"
        m = _limpiar(m, secretos)
        mensajes.append(m)
        log.info(m)

    if registro is not None and exitos:
        registro.anotar(clave, precio, exitos, fuente=_get(anuncio, "fuente"))
    return mensajes
