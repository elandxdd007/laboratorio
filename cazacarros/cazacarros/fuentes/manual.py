"""Modo manual: el usuario pega el texto (y/o el enlace) de un anuncio de Craigslist, OfferUp o Facebook Marketplace.

Esos sitios no permiten automatización, así que aquí NUNCA se descarga la página del enlace: solo se guarda la URL
y se extrae lo que se pueda del texto pegado. El resultado es un Anuncio que se evalúa igual que los demás.
"""
from __future__ import annotations

import hashlib
import re
import urllib.parse

from . import _texto as T
from ._anuncio import nuevo_anuncio
from .nhtsa import vin_valido


# Subastas que se evalúan a mano (no tienen API abierta). fuente -> dominios.
SUBASTAS = {
    "copart": ("copart.com",),
    "iaai": ("iaai.com", "iaa.com"),
    "gobierno": ("govdeals.com", "publicsurplus.com", "gsaauctions.gov", "municibid.com", "govplanet.com",
                 "propertyroom.com", "txsmartbuy.gov", "txsmartbuy.com"),
}
_SUBASTA_EN_TEXTO = [
    ("copart", re.compile(r"\bcopart\b", re.IGNORECASE)),
    ("iaai", re.compile(r"\b(iaai|insurance auto auctions?|iaa auction)\b", re.IGNORECASE)),
    ("gobierno", re.compile(r"\b(govdeals|public\s*surplus|gsa auctions?|municibid|subasta (del )?gobierno|government auction)\b",
                            re.IGNORECASE)),
]


def _host(url: str) -> str:
    return urllib.parse.urlsplit(url if "://" in url else "https://" + url).netloc.lower().split(":")[0]


def tipo_subasta(texto: str, url: str | None) -> str | None:
    """'copart' | 'iaai' | 'gobierno' | None. Manda el dominio del enlace; si no hay enlace, lo que diga el texto."""
    if url:
        host = _host(url)
        for tipo, dominios in SUBASTAS.items():
            if any(host == d or host.endswith("." + d) for d in dominios):
                return tipo
        if fuente_desde_url(url) != "otro":
            return None  # un enlace de Craigslist/Facebook que menciona Copart no es una subasta
    for tipo, patron in _SUBASTA_EN_TEXTO:
        if patron.search(texto or ""):
            return tipo
    return None


def fuente_desde_url(url: str | None) -> str:
    """'craigslist' | 'offerup' | 'facebook' | 'copart' | 'iaai' | 'gobierno' | 'otro'; sin URL -> 'manual'."""
    if not url:
        return "manual"
    host = _host(url)
    for tipo, dominios in SUBASTAS.items():
        if any(host == d or host.endswith("." + d) for d in dominios):
            return tipo
    if host.endswith("craigslist.org"):
        return "craigslist"
    if host.endswith("offerup.com") or host.endswith("offerup.co"):
        return "offerup"
    if host.endswith("facebook.com") or host.endswith("fb.com") or host.endswith("fb.me"):
        return "facebook"
    return "otro"


_IDS_URL = [
    re.compile(r"craigslist\.org/.*?/(\d{8,})\.html"),
    re.compile(r"facebook\.com/marketplace/item/(\d+)"),
    re.compile(r"offerup\.com/item/detail/([\w-]+)"),
]


def _id_fuente(texto: str, url: str | None) -> str:
    if url:
        for patron in _IDS_URL:
            m = patron.search(url)
            if m:
                return m.group(1)
        limpia = url.split("?")[0].split("#")[0].rstrip("/")
        return hashlib.sha1(limpia.encode("utf-8"), usedforsecurity=False).hexdigest()[:16]
    normal = re.sub(r"\s+", " ", texto.strip().lower())
    return hashlib.sha1(normal.encode("utf-8"), usedforsecurity=False).hexdigest()[:16]


def _vendedor(texto: str, url: str | None) -> str | None:
    if url and "craigslist.org" in url:
        if "/cto/" in url:
            return "particular"   # cars & trucks - by owner
        if "/ctd/" in url:
            return "dealer"       # cars & trucks - by dealer
    if re.search(r"\b(dealer|dealership|financing available|buy here pay here|bhph|agencia|financiamiento disponible|se financia|lote de carros)\b", texto, re.IGNORECASE):
        return "dealer"
    if re.search(r"\b(by owner|private seller|due[nñ]o directo|vendo mi|selling my|my car|mi carro)\b", texto, re.IGNORECASE):
        return "particular"
    return None


def desde_texto(texto: str, url: str | None = None, fotos: list[str] | None = None):
    """Convierte un anuncio pegado (texto libre, inglés o español) en un Anuncio.

    Extrae precio ($2,300 / 2.3k), año, marca, modelo, versión, millaje (120k miles / 120,000 mi / 120 mil millas),
    transmisión, carrocería, VIN, zip, días publicado, estado del título, vendedor y enlaces de fotos.
    """
    texto = (texto or "").strip()
    url = (url or "").strip() or None
    if not texto and not url:
        raise ValueError("Pegá el texto del anuncio o al menos el enlace")
    # Si solo hay enlace, a veces el slug trae año/marca/modelo: /2008-honda-civic-lx/...
    analizar = texto
    if url:
        slug = urllib.parse.unquote(urllib.parse.urlsplit(url).path).replace("-", " ").replace("_", " ")
        if not texto:
            analizar = slug
    titulo = T.primera_linea(texto) if texto else T.primera_linea(analizar)

    marca, modelo, posiciones = T.extraer_marca_modelo(analizar)
    anio = T.extraer_anio(analizar, posiciones)
    vin, vin_ok = T.extraer_vin(analizar, validar=vin_valido)
    carroceria = T.extraer_carroceria(analizar) or T.carroceria_tipica(marca, modelo)
    fotos_todas = list(dict.fromkeys((fotos or []) + T.extraer_fotos(texto)))
    precio = T.extraer_precio(titulo)
    if precio is None or precio < T.PRECIO_MINIMO_NORMAL:
        en_texto = T.extraer_precio(analizar)
        if en_texto is not None and (precio is None or en_texto >= T.PRECIO_MINIMO_NORMAL):
            precio = en_texto
    subasta = tipo_subasta(analizar, url)

    advertencias = []
    if vin and not vin_ok:
        advertencias.append("el VIN del texto no pasa el dígito verificador: pedí una foto del VIN")
    if precio is None:
        advertencias.append("no encontré el precio en el texto")
    if not (marca and modelo and anio):
        advertencias.append("faltan año, marca o modelo: completalos a mano")
    if subasta:
        advertencias.append(f"subasta ({subasta}): el precio es la puja o el 'buy now'; se suman las tarifas de subasta")

    return nuevo_anuncio(
        fuente=fuente_desde_url(url),
        id_fuente=_id_fuente(texto, url),
        url=url,
        titulo=titulo,
        texto=texto,
        precio=precio,
        anio=anio,
        marca=marca,
        modelo=modelo,
        version=T.extraer_version(analizar, modelo),
        millaje=T.extraer_millaje(analizar),
        transmision=T.extraer_transmision(analizar),
        carroceria=carroceria,
        vin=vin,
        zip=T.extraer_zip(analizar),
        distancia_millas=T.extraer_distancia(analizar),
        dias_publicado=T.extraer_dias_publicado(analizar),
        fotos=fotos_todas,
        vendedor=_vendedor(analizar, url),
        estado_titulo=T.extraer_estado_titulo(analizar),
        es_subasta=subasta is not None,
        datos_extra={"modo": "manual", "vin_digito_ok": vin_ok if vin else None,
                     "advertencias": advertencias,
                     **({"tipo_subasta": subasta} if subasta else {})},
    )
