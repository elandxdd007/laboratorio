"""eBay Motors por la Browse API oficial (claves en EBAY_CLIENT_ID y EBAY_CLIENT_SECRET).

Documentación oficial:
- Token (client credentials): https://developer.ebay.com/api-docs/static/oauth-client-credentials-grant.html
    POST https://api.ebay.com/identity/v1/oauth2/token
    Authorization: Basic base64(client_id:client_secret)
    grant_type=client_credentials&scope=https://api.ebay.com/oauth/api_scope
- Búsqueda: https://developer.ebay.com/api-docs/buy/browse/resources/item_summary/methods/search
    GET https://api.ebay.com/buy/browse/v1/item_summary/search?category_ids=6001&filter=...&limit=50&offset=0
- Filtros: https://developer.ebay.com/api-docs/buy/ref-buy-browse-filters.html
    price:[..2500],priceCurrency:USD,buyingOptions:{FIXED_PRICE|AUCTION|BEST_OFFER|CLASSIFIED_AD},
    pickupCountry:US,pickupPostalCode:77001,pickupRadius:50,pickupRadiusUnit:mi,
    deliveryOptions:{SELLER_ARRANGED_LOCAL_PICKUP}   (los 4 pickup* van juntos con deliveryOptions)
- Detalle (año, millaje, VIN, título del carro en localizedAspects):
    GET https://api.ebay.com/buy/browse/v1/item/{item_id}
Categoría 6001 = eBay Motors > Cars & Trucks. limit máx. 200, offset múltiplo de limit.
"""
from __future__ import annotations

import base64
import logging
import time
import urllib.parse
from datetime import datetime, timezone

from . import _red
from . import _texto as T
from ._anuncio import nuevo_anuncio

log = logging.getLogger(__name__)

URL_API = "https://api.ebay.com"
RUTA_TOKEN = "/identity/v1/oauth2/token"
RUTA_BUSCAR = "/buy/browse/v1/item_summary/search"
RUTA_ITEM = "/buy/browse/v1/item/{item_id}"
ALCANCE = "https://api.ebay.com/oauth/api_scope"
CATEGORIA_CARROS = "6001"
LIMITE = 50

CARROCERIA_A_EBAY = {"sedan": "Sedan", "cupe": "Coupe", "hatchback": "Hatchback",
                     "pickup": "Pickup", "suv": "SUV", "van": "Minivan/Van"}


def armar_filtro(config: dict) -> str:
    partes = []
    if config.get("precio_max"):
        partes += [f"price:[..{int(config['precio_max'])}]", "priceCurrency:USD"]
    partes.append("buyingOptions:{FIXED_PRICE|AUCTION|BEST_OFFER|CLASSIFIED_AD}")
    partes += [
        "pickupCountry:US",
        f"pickupPostalCode:{config.get('zip', '77001')}",
        f"pickupRadius:{int(config.get('radio_millas', 50))}",
        "pickupRadiusUnit:mi",
        "deliveryOptions:{SELLER_ARRANGED_LOCAL_PICKUP}",
    ]
    return ",".join(partes)


def armar_aspectos(config: dict) -> str | None:
    if not config.get("ebay_filtrar_carroceria", True):
        return None
    tipos = [CARROCERIA_A_EBAY[c] for c in config.get("carrocerias", []) if c in CARROCERIA_A_EBAY]
    if not tipos:
        return None
    return f"categoryId:{CATEGORIA_CARROS},Body Type:{{{'|'.join(tipos)}}}"


def _dias_desde(fecha_iso: str | None) -> int | None:
    if not fecha_iso:
        return None
    try:
        f = datetime.fromisoformat(fecha_iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    return max(0, (datetime.now(timezone.utc) - f).days)


def _aspectos(item: dict) -> dict[str, str]:
    """localizedAspects [{name, value}] -> {'year': '2007', 'make': 'Honda', ...} en minúsculas."""
    salida = {}
    for a in item.get("localizedAspects") or []:
        nombre = str(a.get("name", "")).strip().lower()
        if nombre:
            salida[nombre] = str(a.get("value", "")).strip()
    return salida


def _buscar_aspecto(aspectos: dict, *claves) -> str | None:
    for c in claves:
        if aspectos.get(c):
            return aspectos[c]
    for c in claves:
        for nombre, valor in aspectos.items():
            if nombre.startswith(c + " ") or nombre.startswith(c + "("):
                return valor or None
    return None


def _estado_titulo_ebay(valor: str | None) -> str | None:
    if not valor:
        return None
    v = valor.lower()
    if "salvage" in v:
        return "salvage"
    if "rebuilt" in v or "reconstructed" in v:
        return "rebuilt"
    if "bond" in v:
        return "bonded"
    if "clear" in v or "clean" in v:
        return "limpio"
    if "no title" in v or "lien" in v:
        return "sin_titulo"
    return None


def a_anuncio(item: dict, detalle: dict | None = None):
    """Convierte un itemSummary (y opcionalmente el getItem) de eBay en Anuncio. Función pura."""
    datos = {**item, **(detalle or {})}
    aspectos = _aspectos(datos)
    titulo = datos.get("title") or ""
    opciones = datos.get("buyingOptions") or []
    es_subasta = "AUCTION" in opciones
    precio_obj = (datos.get("currentBidPrice") if es_subasta and datos.get("currentBidPrice") else datos.get("price")) or {}
    try:
        precio = float(precio_obj.get("value")) if precio_obj.get("value") is not None else None
    except (TypeError, ValueError):
        precio = None

    marca = T.normalizar_marca(_buscar_aspecto(aspectos, "make"))
    modelo = T.normalizar_modelo(marca, _buscar_aspecto(aspectos, "model"))
    if not (marca and modelo):
        m2, mo2, _ = T.extraer_marca_modelo(titulo)
        marca, modelo = marca or m2, modelo or mo2
    anio_txt = _buscar_aspecto(aspectos, "year")
    anio = int(anio_txt) if anio_txt and anio_txt.isdigit() else T.extraer_anio(titulo)
    millaje_txt = _buscar_aspecto(aspectos, "mileage")
    millaje = None
    if millaje_txt:
        dig = "".join(ch for ch in millaje_txt if ch.isdigit())
        millaje = int(dig) if dig else None
    vin = _buscar_aspecto(aspectos, "vin (vehicle identification number)", "vin")
    texto = datos.get("shortDescription") or datos.get("description") or ""
    ubic = datos.get("itemLocation") or {}
    dist = datos.get("distanceFromPickupLocation") or {}
    distancia = None
    if dist.get("value") is not None:
        try:
            distancia = float(dist["value"])
            if str(dist.get("unitOfMeasure", "")).upper().startswith("KILO"):
                distancia = round(distancia * 0.621371, 1)
        except (TypeError, ValueError):
            distancia = None
    fotos = []
    if (datos.get("image") or {}).get("imageUrl"):
        fotos.append(datos["image"]["imageUrl"])
    fotos += [i.get("imageUrl") for i in datos.get("additionalImages") or [] if i.get("imageUrl")]
    tipo_cuenta = ((datos.get("seller") or {}).get("sellerAccountType") or "").upper()
    vendedor = {"BUSINESS": "dealer", "INDIVIDUAL": "particular"}.get(tipo_cuenta)

    return nuevo_anuncio(
        fuente="ebay",
        id_fuente=str(datos.get("itemId") or ""),
        url=datos.get("itemWebUrl"),
        titulo=titulo,
        texto=texto,
        precio=precio,
        anio=anio,
        marca=marca,
        modelo=modelo,
        version=_buscar_aspecto(aspectos, "trim"),
        millaje=millaje if millaje is not None else T.extraer_millaje(titulo + " " + texto),
        transmision=T.normalizar_transmision(_buscar_aspecto(aspectos, "transmission")) or T.extraer_transmision(titulo + " " + texto),
        carroceria=(T.normalizar_carroceria(_buscar_aspecto(aspectos, "body type")) or T.extraer_carroceria(titulo)
                    or T.carroceria_tipica(marca, modelo)),
        vin=(vin.upper() if vin else None),
        zip=ubic.get("postalCode"),  # eBay lo anonimiza: "770**"
        distancia_millas=distancia,
        dias_publicado=_dias_desde(datos.get("itemCreationDate")),
        fotos=list(dict.fromkeys(fotos)),
        vendedor=vendedor,
        estado_titulo=_estado_titulo_ebay(_buscar_aspecto(aspectos, "vehicle title", "title status")) or T.extraer_estado_titulo(texto),
        es_subasta=es_subasta,
        datos_extra={
            "buyingOptions": opciones,
            "fin_subasta": datos.get("itemEndDate"),
            "pujas": datos.get("bidCount"),
            "precio_compralo_ya": (datos.get("price") or {}).get("value") if es_subasta else None,
            "vendedor_usuario": (datos.get("seller") or {}).get("username"),
            "vendedor_feedback": (datos.get("seller") or {}).get("feedbackPercentage"),
            "ciudad": ubic.get("city"),
            "estado": ubic.get("stateOrProvince"),
            "condicion": datos.get("condition"),
        },
    )


class Ebay:
    nombre = "ebay"

    def __init__(self):
        self._token: str | None = None
        self._vence: float = 0.0

    def disponible(self, secretos: dict) -> tuple[bool, str]:
        s = secretos or {}
        faltan = [k for k in ("EBAY_CLIENT_ID", "EBAY_CLIENT_SECRET") if not s.get(k)]
        if faltan:
            return False, "falta " + " y ".join(faltan)
        return True, "ok"

    def _secretos(self, secretos: dict) -> list[str]:
        ocultos = [secretos.get("EBAY_CLIENT_ID", ""), secretos.get("EBAY_CLIENT_SECRET", "")]
        if self._token:
            ocultos.append(self._token)
        return ocultos

    def token(self, secretos: dict, base: str = URL_API) -> str:
        if self._token and time.time() < self._vence - 60:
            return self._token
        cred = f"{secretos['EBAY_CLIENT_ID']}:{secretos['EBAY_CLIENT_SECRET']}".encode("utf-8")
        cuerpo = urllib.parse.urlencode({"grant_type": "client_credentials", "scope": ALCANCE}).encode("ascii")
        datos = _red.pedir_json(
            base + RUTA_TOKEN, datos=cuerpo, metodo="POST", secretos=self._secretos(secretos),
            headers={"Authorization": "Basic " + base64.b64encode(cred).decode("ascii"),
                     "Content-Type": "application/x-www-form-urlencoded"})
        self._token = datos.get("access_token")
        if not self._token:
            raise _red.ErrorFuente("eBay no devolvió access_token")
        self._vence = time.time() + float(datos.get("expires_in", 7200))
        return self._token

    def _cabeceras(self, token: str, config: dict) -> dict:
        return {"Authorization": f"Bearer {token}",
                "X-EBAY-C-MARKETPLACE-ID": config.get("ebay_marketplace", "EBAY_US"),
                "X-EBAY-C-ENDUSERCTX": f"contextualLocation=country%3DUS%2Czip%3D{config.get('zip', '77001')}"}

    def buscar(self, config: dict, secretos: dict) -> list:
        ok, _ = self.disponible(secretos)
        if not ok:
            return []
        base = config.get("ebay_url_base", URL_API)
        try:
            token = self.token(secretos, base)
        except _red.ErrorFuente as e:
            log.warning("eBay token: %s", e)
            return []
        params = {"category_ids": CATEGORIA_CARROS, "filter": armar_filtro(config), "limit": LIMITE,
                  "fieldgroups": "EXTENDED"}
        aspectos = armar_aspectos(config)
        if aspectos:
            params["aspect_filter"] = aspectos
        paginas = max(1, int(config.get("ebay_paginas", 2)))
        resumenes = []
        for pagina in range(paginas):
            params["offset"] = pagina * LIMITE
            try:
                datos = _red.pedir_json(base + RUTA_BUSCAR, params=params, headers=self._cabeceras(token, config),
                                        secretos=self._secretos(secretos))
            except _red.ErrorFuente as e:
                log.warning("eBay búsqueda: %s", e)
                break
            items = datos.get("itemSummaries") or []
            resumenes += items
            if len(items) < LIMITE or not datos.get("next"):
                break
        detalle_max = int(config.get("ebay_detalle_max", 20))
        anuncios, vistos = [], set()
        for i, item in enumerate(resumenes):
            if item.get("itemId") in vistos:
                continue
            vistos.add(item.get("itemId"))
            detalle = None
            if i < detalle_max and item.get("itemId"):
                try:
                    ruta = RUTA_ITEM.format(item_id=urllib.parse.quote(item["itemId"], safe=""))
                    detalle = _red.pedir_json(base + ruta, headers=self._cabeceras(token, config),
                                              secretos=self._secretos(secretos))
                except _red.ErrorFuente as e:
                    log.info("eBay detalle %s: %s", item.get("itemId"), e)
            anuncios.append(a_anuncio(item, detalle))
        return anuncios
