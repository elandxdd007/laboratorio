"""Precios de anuncios parecidos en la zona, para estimar el valor de reventa (la mediana la saca valor.py).

Parecido = misma marca y modelo, año ±2, millaje dentro de ±40.000 millas (configurable).
1. Si hay MARKETCHECK_API_KEY: listados activos de Marketcheck alrededor del zip.
2. Si no (o si Marketcheck falla): anuncios guardados en la base local (cazacarros.db.Base de Cris 2).
"""
from __future__ import annotations

import logging
import os

from . import _red
from . import marketcheck

log = logging.getLogger(__name__)

PRECIO_MINIMO_CREIBLE = 300.0   # "$1", "$100" suelen ser anuncios trampa o de enganche


def _campo(obj, nombre):
    if isinstance(obj, dict):
        if nombre in obj:
            return obj[nombre]
        if obj.get("anuncio") is not None:   # fila con forma {"anuncio": ..., "evaluacion": ...}
            return _campo(obj["anuncio"], nombre)
        return None
    return getattr(obj, nombre, None)


def es_parecido(base, otro, anios: int = 2, margen_millas: int = 40000) -> bool:
    if not otro:
        return False
    mb, mo = (str(_campo(base, "marca") or "").lower(), str(_campo(base, "modelo") or "").lower())
    if not mb or not mo:
        return False
    if str(_campo(otro, "marca") or "").lower() != mb or str(_campo(otro, "modelo") or "").lower() != mo:
        return False
    ab, ao = _campo(base, "anio"), _campo(otro, "anio")
    if ab and ao and abs(int(ab) - int(ao)) > anios:
        return False
    if ab and not ao:
        return False
    kb, ko = _campo(base, "millaje"), _campo(otro, "millaje")
    if kb and ko and abs(int(kb) - int(ko)) > margen_millas:
        return False
    return True


def _misma_publicacion(base, otro) -> bool:
    vb, vo = _campo(base, "vin"), _campo(otro, "vin")
    if vb and vo and str(vb).upper() == str(vo).upper():
        return True
    cb = f"{_campo(base, 'fuente')}:{_campo(base, 'id_fuente')}"
    co = _campo(otro, "clave") or f"{_campo(otro, 'fuente')}:{_campo(otro, 'id_fuente')}"
    return cb == co


def _precio_valido(p) -> float | None:
    try:
        p = float(p)
    except (TypeError, ValueError):
        return None
    return p if p >= PRECIO_MINIMO_CREIBLE else None


def desde_marketcheck(anuncio, config: dict, clave: str) -> list[float]:
    listados = marketcheck.buscar_comparables(
        _campo(anuncio, "marca"), _campo(anuncio, "modelo"), _campo(anuncio, "anio"),
        _campo(anuncio, "millaje"), config, clave)
    precios = []
    for l in listados:
        vin = _campo(anuncio, "vin")
        if vin and l.get("vin") and str(l["vin"]).upper() == str(vin).upper():
            continue
        p = _precio_valido(l.get("price"))
        if p is not None:
            precios.append(p)
    return precios


def _abrir_base(config: dict):
    ruta = config.get("db")
    if not ruta or not os.path.exists(ruta):
        return None
    try:
        from cazacarros.db import Base  # de Cris 2
    except ImportError:
        return None
    try:
        return Base(ruta)
    except Exception as e:  # base corrupta o vieja: no frenar la evaluación
        log.warning("No pude abrir la base para comparables: %s", e)
        return None


def _clave_de(anuncio) -> str:
    return _campo(anuncio, "clave") or f"{_campo(anuncio, 'fuente')}:{_campo(anuncio, 'id_fuente')}"


def desde_base(anuncio, config: dict, base=None) -> list[float]:
    """Precios de la base local. Usa Base.comparables (de Cris 2: ya filtra descartados salvo los "caros",
    títulos no limpios, Marketcheck, eBay vencido y demo). Si la base es otra, cae a listar(para_comparables)."""
    base = base if base is not None else _abrir_base(config)
    if base is None:
        return []
    marca, modelo, anio = _campo(anuncio, "marca"), _campo(anuncio, "modelo"), _campo(anuncio, "anio")
    clave = _clave_de(anuncio)
    incluir_demo = str(_campo(anuncio, "fuente") or "").lower() == "demo"
    anios = int(config.get("anios_comparables", 2))
    metodo = getattr(base, "comparables", None)
    if callable(metodo):
        try:
            try:
                precios = metodo(marca, modelo, anio, excluir_clave=clave, incluir_demo=incluir_demo,
                                 margen_anios=anios)
            except TypeError:
                precios = metodo(marca, modelo, anio, excluir_clave=clave, incluir_demo=incluir_demo)
            return [p for p in (_precio_valido(x) for x in precios or []) if p is not None]
        except Exception as e:  # base vieja o rota: probar con listar
            log.warning("Base.comparables falló (%s); uso listar()", e)
    filtros = {"para_comparables": True, "incluir_demo": incluir_demo, "marca": marca, "modelo": modelo}
    try:
        filas = base.listar(orden="puntaje", filtros=filtros)
    except TypeError:
        filas = base.listar()
    except Exception as e:
        log.warning("No pude leer comparables de la base: %s", e)
        return []
    margen = int(config.get("margen_millaje_comparables", 40000))
    precios = []
    for fila in filas or []:
        if _misma_publicacion(anuncio, fila):
            continue
        if not es_parecido(anuncio, fila, anios, margen):
            continue
        p = _precio_valido(_campo(fila, "precio"))
        if p is not None:
            precios.append(p)
    return precios

def comparables(anuncio, config: dict, secretos: dict, base=None) -> list[float]:
    """Lista de precios de anuncios parecidos en la zona (vacía si no hay datos)."""
    if not (_campo(anuncio, "marca") and _campo(anuncio, "modelo")):
        return []
    clave = (secretos or {}).get("MARKETCHECK_API_KEY")
    if clave:
        try:
            precios = desde_marketcheck(anuncio, config, clave)
            if precios:
                return precios
        except _red.ErrorFuente as e:
            log.warning("Marketcheck comparables: %s (uso la base local)", e)
    return desde_base(anuncio, config, base)
