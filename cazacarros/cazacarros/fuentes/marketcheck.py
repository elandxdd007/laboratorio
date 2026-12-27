"""Marketcheck: agregador de anuncios de carros con API oficial (clave en MARKETCHECK_API_KEY).

Documentación oficial:
- Búsqueda de inventario (dealers): https://docs.marketcheck.com/docs/api/cars/inventory/inventory-search
    GET https://api.marketcheck.com/v2/search/car/active?api_key=..&car_type=used&zip=..&radius=..
        &price_range=0-2500&body_type=Sedan,Coupe,Hatchback&rows=50&start=0
- Particulares (FSBO, plan más caro): https://docs.marketcheck.com/docs/api/cars/inventory/private-party-search
    GET https://api.marketcheck.com/v2/search/car/fsbo/active  (mismos parámetros, seller_type = "fsbo")
rows máximo 50; start es el desplazamiento (0, 50, 100...). Respuesta: {"num_found": n, "listings": [...]}.

Cuota (plan gratis: 500 llamadas al mes)
----------------------------------------
Antes una búsqueda gastaba ~102 llamadas: 2 páginas + 1 de comparables por CADA anuncio (4 búsquedas al mes).
Ahora cada búsqueda abre una "sesión" en memoria:
- tope de llamadas por búsqueda: `marketcheck_max_llamadas` (por defecto 10). Llegado el tope no se llama más:
  las páginas se cortan y los comparables salen de la base local.
- comparables agrupados por (marca, modelo, año): 1 llamada por grupo; el millaje parecido se filtra aquí.
- la caché vive SOLO en memoria y solo durante la búsqueda (se borra al empezar la siguiente o a los
  `marketcheck_sesion_minutos`, 60 por defecto). Nada se guarda en disco: los términos de Marketcheck no lo permiten.
Cuenta: una búsqueda típica = 2 páginas + 1 llamada por cada modelo-año distinto, con techo de 10.
Con el techo, 500 / 10 = al menos 50 búsquedas al mes (~1,6 por día). Bajar `marketcheck_paginas` a 1 o el tope
a 5 da 100 búsquedas al mes. `informe_llamadas()` dice al final cuántas se gastaron.
"""
from __future__ import annotations

import logging
import time
from contextlib import contextmanager

from . import _red
from . import _texto as T
from ._anuncio import nuevo_anuncio

log = logging.getLogger(__name__)

URL_BASE = "https://api.marketcheck.com/v2"
RUTA_DEALERS = "/search/car/active"
RUTA_PARTICULARES = "/search/car/fsbo/active"
FILAS_MAX = 50

MAX_LLAMADAS_POR_DEFECTO = 10
SESION_MINUTOS_POR_DEFECTO = 60


class LimiteAlcanzado(_red.ErrorFuente):
    """Se llegó al tope de llamadas a Marketcheck de esta búsqueda."""


class Sesion:
    """Contador de llamadas + caché de comparables en memoria, para UNA búsqueda."""

    def __init__(self, max_llamadas: int = MAX_LLAMADAS_POR_DEFECTO, minutos: float = SESION_MINUTOS_POR_DEFECTO):
        self.max_llamadas = max(0, int(max_llamadas))
        self.vence = time.monotonic() + float(minutos) * 60
        self.llamadas = 0
        self.desde_cache = 0
        self.bloqueadas = 0
        self._cache: dict[tuple, list[dict]] = {}
        self._avisado = False

    def vencida(self) -> bool:
        return time.monotonic() >= self.vence

    def resumen(self) -> dict:
        return {"llamadas": self.llamadas, "max_llamadas": self.max_llamadas, "desde_cache": self.desde_cache,
                "bloqueadas": self.bloqueadas, "grupos_comparables": len(self._cache)}

    def llamar(self, url: str, params: dict, clave: str) -> dict:
        if self.llamadas >= self.max_llamadas:
            self.bloqueadas += 1
            if not self._avisado:
                self._avisado = True
                log.warning("Marketcheck: llegué al tope de %d llamadas en esta búsqueda (marketcheck_max_llamadas); "
                            "lo que falte sale de la base local", self.max_llamadas)
            raise LimiteAlcanzado(f"tope de {self.max_llamadas} llamadas a Marketcheck en esta búsqueda")
        self.llamadas += 1  # cuenta aunque falle: la llamada puede gastar cuota igual
        return _red.pedir_json(url, params=params, secretos=[clave])

    def limpiar(self) -> None:
        self._cache.clear()


_sesion: Sesion | None = None


def iniciar_sesion(config: dict) -> Sesion:
    """Empieza una búsqueda: contador en 0 y caché vacía (la anterior se descarta)."""
    global _sesion
    if _sesion is not None:
        _sesion.limpiar()
    _sesion = Sesion(config.get("marketcheck_max_llamadas", MAX_LLAMADAS_POR_DEFECTO),
                     config.get("marketcheck_sesion_minutos", SESION_MINUTOS_POR_DEFECTO))
    return _sesion


def sesion_activa(config: dict) -> Sesion:
    if _sesion is None or _sesion.vencida():
        return iniciar_sesion(config)
    return _sesion


def terminar_sesion() -> dict | None:
    """Cierra la búsqueda: borra la caché y devuelve el resumen de llamadas."""
    global _sesion
    if _sesion is None:
        return None
    resumen = _sesion.resumen()
    _sesion.limpiar()
    _sesion = None
    return resumen


@contextmanager
def sesion(config: dict):
    """with marketcheck.sesion(config) as s: ... buscar y evaluar ...; s.resumen() al final."""
    s = iniciar_sesion(config)
    try:
        yield s
    finally:
        if _sesion is s:
            terminar_sesion()


def resumen_sesion() -> dict | None:
    return _sesion.resumen() if _sesion is not None else None


def informe_llamadas(resumen: dict | None = None) -> str:
    r = resumen or resumen_sesion()
    if not r:
        return "Marketcheck: 0 llamadas"
    return (f"Marketcheck: {r['llamadas']} de {r['max_llamadas']} llamadas en esta búsqueda "
            f"({r['desde_cache']} comparables desde la caché en memoria, {r['bloqueadas']} frenadas por el tope)")


CARROCERIA_A_MARKETCHECK = {"sedan": "Sedan", "cupe": "Coupe", "hatchback": "Hatchback",
                            "pickup": "Pickup", "suv": "SUV", "van": "Minivan"}


def parametros_busqueda(config: dict, clave: str, start: int = 0) -> dict:
    params = {
        "api_key": clave,
        "car_type": "used",
        "zip": str(config.get("zip", "77001")),
        "radius": int(config.get("radio_millas", 50)),
        "rows": FILAS_MAX,
        "start": start,
        "sort_by": "price",
        "sort_order": "asc",
    }
    precio_max = config.get("precio_max")
    if precio_max:
        params["price_range"] = f"0-{int(precio_max)}"
    tipos = [CARROCERIA_A_MARKETCHECK[c] for c in config.get("carrocerias", []) if c in CARROCERIA_A_MARKETCHECK]
    if tipos:
        params["body_type"] = ",".join(tipos)
    return params


def _numero(v):
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def a_anuncio(listado: dict):
    """Convierte un elemento de `listings` de Marketcheck en Anuncio (función pura, se prueba con fixtures)."""
    build = listado.get("build") or {}
    dealer = listado.get("dealer") or {}
    media = listado.get("media") or {}
    ubicacion = listado.get("location") or listado.get("car_location") or {}
    marca = T.normalizar_marca(build.get("make"))
    modelo = T.normalizar_modelo(marca, build.get("model"))
    tipo_vendedor = (listado.get("seller_type") or "").lower()
    vendedor = {"dealer": "dealer", "fsbo": "particular", "private": "particular"}.get(tipo_vendedor)
    titulo_limpio = listado.get("carfax_clean_title")
    millaje = _numero(listado.get("miles"))
    anio = build.get("year")
    texto = listado.get("seller_comments") or listado.get("description") or ""
    return nuevo_anuncio(
        fuente="marketcheck",
        id_fuente=str(listado.get("id") or listado.get("vin") or ""),
        url=listado.get("vdp_url"),
        titulo=listado.get("heading") or T.nombre_vehiculo(anio, marca, modelo),
        texto=texto,
        precio=_numero(listado.get("price")),
        anio=int(anio) if anio else None,
        marca=marca,
        modelo=modelo,
        version=build.get("trim"),
        millaje=int(millaje) if millaje is not None else None,
        transmision=T.normalizar_transmision(build.get("transmission")),
        carroceria=T.normalizar_carroceria(build.get("body_type")) or T.carroceria_tipica(marca, modelo),
        vin=(listado.get("vin") or None),
        zip=dealer.get("zip") or ubicacion.get("zip") or listado.get("zip"),
        distancia_millas=_numero(listado.get("dist")),
        dias_publicado=listado.get("dom_active") if listado.get("dom_active") is not None else listado.get("dom"),
        fotos=list(media.get("photo_links") or []),
        vendedor=vendedor,
        estado_titulo="limpio" if titulo_limpio is True else None,
        es_subasta=False,
        datos_extra={
            "seller_type": listado.get("seller_type"),
            "inventory_type": listado.get("inventory_type"),
            "source": listado.get("source"),
            "dealer": dealer.get("name"),
            "ciudad": dealer.get("city") or ubicacion.get("city"),
            "estado": dealer.get("state") or ubicacion.get("state"),
            "dom": listado.get("dom"),
            "first_seen_at": listado.get("first_seen_at_date") or listado.get("first_seen_at"),
            "carfax_1_owner": listado.get("carfax_1_owner"),
            "carfax_clean_title": titulo_limpio,
        },
    )


class Marketcheck:
    nombre = "marketcheck"

    def disponible(self, secretos: dict) -> tuple[bool, str]:
        if not (secretos or {}).get("MARKETCHECK_API_KEY"):
            return False, "falta MARKETCHECK_API_KEY"
        return True, "ok"

    def _rutas(self, config: dict) -> list[str]:
        rutas = [RUTA_DEALERS] if config.get("marketcheck_dealers", True) else []
        if config.get("marketcheck_particulares", False):
            rutas.append(RUTA_PARTICULARES)
        return rutas

    def buscar(self, config: dict, secretos: dict) -> list:
        ok, _motivo = self.disponible(secretos)
        if not ok:
            return []
        clave = secretos["MARKETCHECK_API_KEY"]
        paginas = max(1, int(config.get("marketcheck_paginas", 2)))
        base = config.get("marketcheck_url_base", URL_BASE)
        s = iniciar_sesion(config)  # búsqueda nueva: contador y caché de comparables desde cero
        anuncios, vistos = [], set()
        for ruta in self._rutas(config):
            for pagina in range(paginas):
                params = parametros_busqueda(config, clave, start=pagina * FILAS_MAX)
                try:
                    datos = s.llamar(base + ruta, params, clave)
                except _red.ErrorFuente as e:
                    log.warning("Marketcheck %s: %s", ruta, e)
                    break
                listados = datos.get("listings") or []
                for l in listados:
                    a = a_anuncio(l)
                    if a.id_fuente and a.id_fuente not in vistos:
                        vistos.add(a.id_fuente)
                        anuncios.append(a)
                total = int(datos.get("num_found") or 0)
                if len(listados) < FILAS_MAX or (pagina + 1) * FILAS_MAX >= total:
                    break
        log.info(informe_llamadas(s.resumen()))
        return anuncios


def buscar_comparables(marca: str, modelo: str, anio: int | None, millaje: int | None, config: dict,
                       clave: str) -> list[dict]:
    """Listados activos parecidos (mismo modelo, año ±2, millaje parecido) para estimar el valor de reventa.

    1 llamada por (marca, modelo, año) en cada búsqueda: los demás anuncios del mismo grupo usan la caché en
    memoria de la sesión. El millaje se filtra aquí, sobre lo que trajo la llamada. Puede lanzar LimiteAlcanzado.
    """
    s = sesion_activa(config)
    grupo = (str(marca).lower(), str(modelo).lower(), int(anio) if anio else None)
    if grupo in s._cache:
        s.desde_cache += 1
        listados = s._cache[grupo]
    else:
        params = {
            "api_key": clave, "car_type": "used", "make": marca, "model": modelo,
            "zip": str(config.get("zip", "77001")),
            "radius": int(config.get("radio_comparables_millas", max(int(config.get("radio_millas", 50)), 100))),
            "rows": FILAS_MAX, "start": 0,
        }
        if anio:
            anios = int(config.get("anios_comparables", 2))
            params["year_range"] = f"{anio - anios}-{anio + anios}"
        base = config.get("marketcheck_url_base", URL_BASE)
        datos = s.llamar(base + RUTA_DEALERS, params, clave)
        # En memoria solo lo mínimo (precio, millas, VIN) y solo mientras dura la búsqueda.
        listados = [{"price": l.get("price"), "miles": l.get("miles"), "vin": l.get("vin")}
                    for l in datos.get("listings") or []]
        s._cache[grupo] = listados
    if millaje:
        margen = int(config.get("margen_millaje_comparables", 40000))
        listados = [l for l in listados
                    if l.get("miles") in (None, "") or abs(float(l["miles"]) - float(millaje)) <= margen]
    return list(listados)
