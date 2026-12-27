"""Eliminación de duplicados entre fuentes (el mismo carro publicado en varios sitios).

Criterio:
1. Mismo VIN (17 caracteres) = mismo carro.
2. Sin VIN: mismo año, marca y modelo, millaje parecido (2 % o 1,500 millas) y precio parecido
   (10 % o $150). Si a alguno le falta el millaje, hace falta además que el título sea casi igual
   y el precio esté dentro del 5 %.

Se queda el anuncio con más información (VIN, fotos, texto) y anota las claves de los otros
en ``datos_extra["duplicados"]``.
"""

from __future__ import annotations

import copy
import re

from .modelos import Anuncio
from .normalizar import normalizar
from .textos import limpiar


def _riqueza(a: Anuncio) -> tuple:
    return (bool(a.vin), len(a.fotos), len(a.texto or ""), a.precio is not None, a.millaje is not None)


def _cerca(x: float, y: float, rel: float, absoluto: float) -> bool:
    return abs(x - y) <= max(absoluto, rel * max(abs(x), abs(y)))


def _titulo_base(a: Anuncio) -> str:
    return re.sub(r"[^a-z0-9]+", " ", limpiar(a.titulo)).strip()


def son_el_mismo(a: Anuncio, b: Anuncio) -> bool:
    if a.vin and b.vin and len(a.vin) == 17 and len(b.vin) == 17:
        return a.vin.upper() == b.vin.upper()
    if not (a.anio and b.anio and a.anio == b.anio):
        return False
    if not (a.marca and b.marca and a.marca.lower() == b.marca.lower()):
        return False
    if not (a.modelo and b.modelo and a.modelo.lower() == b.modelo.lower()):
        return False
    if a.precio is None or b.precio is None:
        return False
    if a.millaje is not None and b.millaje is not None:
        return _cerca(a.millaje, b.millaje, 0.02, 1500) and _cerca(a.precio, b.precio, 0.10, 150)
    return _titulo_base(a) == _titulo_base(b) and _cerca(a.precio, b.precio, 0.05, 0)


def deduplicar(anuncios: list[Anuncio]) -> list[Anuncio]:
    """Devuelve la lista sin duplicados, en el orden de aparición del primer anuncio de cada grupo."""
    grupos: list[list[Anuncio]] = []
    normalizados: list[list[Anuncio]] = []
    for original in anuncios:
        n = normalizar(original)
        for grupo, norms in zip(grupos, normalizados, strict=True):
            if any(son_el_mismo(n, otro) for otro in norms):
                grupo.append(original)
                norms.append(n)
                break
        else:
            grupos.append([original])
            normalizados.append([n])
    salida = []
    for grupo in grupos:
        if len(grupo) == 1:
            salida.append(grupo[0])
            continue
        mejor = copy.deepcopy(max(grupo, key=_riqueza))
        otros = [a.clave for a in grupo if a.clave != mejor.clave]
        previos = list(mejor.datos_extra.get("duplicados", []))
        mejor.datos_extra["duplicados"] = previos + [c for c in otros if c not in previos]
        precios = [a.precio for a in grupo if a.precio is not None]
        if precios and mejor.precio is not None and min(precios) < mejor.precio:
            mejor.datos_extra["precio_mas_bajo_visto"] = min(precios)
        salida.append(mejor)
    return salida
