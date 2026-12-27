"""Detección de fallas en el texto del anuncio y estimación del costo de reparación.

La tabla vive en ``cazacarros/datos/fallas.csv`` y se puede editar con Excel o un editor de texto:

    clave, nombre, patrones (regex sobre texto en minúsculas, sin tildes ni apóstrofes),
    costo_piezas (USD), horas, dificultad (1-5), grave (si/no), incluye (claves separadas por ";"), nota

- Solo se cuentan menciones de PROBLEMAS: "new battery" o "water pump was replaced" no son fallas.
- Las negaciones no cuentan: "no check engine light".
- ``incluye``: si se detecta una falla que incluye a otras, esas otras no se suman dos veces
  (ej. la correa de distribución incluye la bomba de agua; la bomba de gasolina explica "no arranca").
- ``grave = si`` significa motor/transmisión comprometidos (cadena, junta de culata).
"""

from __future__ import annotations

import csv
import os
import re
from pathlib import Path

from .textos import buscar, fragmento, limpiar

TABLA_DEFAULT = Path(__file__).resolve().parent / "datos" / "fallas.csv"
_CACHE: dict[str, tuple[float, list[dict]]] = {}


def _a_bool(v) -> bool:
    return limpiar(str(v)).strip() in ("si", "s", "yes", "y", "true", "1", "x")


def cargar_tabla(ruta: str | os.PathLike | None = None) -> list[dict]:
    """Lee la tabla de fallas (con caché que se invalida si el archivo cambia)."""
    ruta = str(ruta or TABLA_DEFAULT)
    mtime = os.path.getmtime(ruta)
    if ruta in _CACHE and _CACHE[ruta][0] == mtime:
        return _CACHE[ruta][1]
    filas = []
    with open(ruta, encoding="utf-8-sig", newline="") as fh:
        for i, fila in enumerate(csv.DictReader(fh), start=2):
            clave = (fila.get("clave") or "").strip()
            if not clave or clave.startswith("#"):
                continue
            try:
                rx = re.compile(fila["patrones"])
            except re.error as e:
                raise ValueError(f"fallas.csv línea {i} ({clave}): patrón inválido: {e}") from e
            filas.append({
                "clave": clave,
                "nombre": (fila.get("nombre") or clave).strip(),
                "rx": rx,
                "costo_piezas": float(fila.get("costo_piezas") or 0),
                "horas": float(fila.get("horas") or 0),
                "dificultad": int(float(fila.get("dificultad") or 3)),
                "grave": _a_bool(fila.get("grave", "no")),
                "incluye": [c.strip() for c in (fila.get("incluye") or "").split(";") if c.strip()],
                "nota": (fila.get("nota") or "").strip(),
            })
    _CACHE[ruta] = (mtime, filas)
    return filas


def detectar_fallas(texto: str, tabla: list[dict] | str | None = None) -> list[dict]:
    """Fallas mencionadas en el texto. Cada una: clave, nombre, costo_piezas, horas, dificultad,
    grave, nota y ``evidencia`` (el pedacito de texto que la disparó)."""
    filas = tabla if isinstance(tabla, list) else cargar_tabla(tabla)
    t = limpiar(texto)
    halladas: dict[str, dict] = {}
    for fila in filas:
        coincidencias = buscar(t, fila["rx"], negable=True, saltar_reparado=True)
        if coincidencias:
            d = {k: v for k, v in fila.items() if k != "rx"}
            d["evidencia"] = fragmento(t, coincidencias[0])
            halladas[fila["clave"]] = d
    # Quitar las que quedan cubiertas por otra (incluye)
    cubiertas = set()
    for d in halladas.values():
        cubiertas.update(c for c in d["incluye"] if c != d["clave"])
    return [d for c, d in halladas.items() if c not in cubiertas]


def estimar(fallas: list[dict], *, tarifa_hora: float = 0.0, base: float = 0.0,
            imprevistos: float = 0.0) -> float:
    """Costo estimado: base + (piezas + horas * tarifa_hora) * (1 + imprevistos).

    Con los valores por defecto es solo la suma de piezas (mano de obra propia)."""
    piezas = sum(f["costo_piezas"] + f["horas"] * tarifa_hora for f in fallas)
    return round(base + piezas * (1 + imprevistos), 2)


def estimar_con_config(fallas: list[dict], config: dict) -> float:
    return estimar(fallas, tarifa_hora=float(config.get("tarifa_hora", 0.0)),
                   base=float(config.get("reparacion_base", 0.0)),
                   imprevistos=float(config.get("reparacion_imprevistos", 0.0)))


def nombre_falla(clave: str, tabla: list[dict] | str | None = None) -> str:
    """Nombre legible de una falla ("bomba_agua" -> "Bomba de agua")."""
    try:
        filas = tabla if isinstance(tabla, list) else cargar_tabla(tabla)
    except (OSError, ValueError):
        filas = []
    for f in filas:
        if f["clave"] == clave:
            return f["nombre"]
    return clave.replace("_", " ")
