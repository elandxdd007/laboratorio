"""Valor de reventa: mediana de anuncios comparables en la zona.

Los comparables son precios PEDIDOS (no vendidos), así que la mediana es una referencia
de mercado; ``factor_reventa`` en la config permite ser más conservador.
"""

from __future__ import annotations

import statistics


def limpiar_precios(precios, minimo_creible: float = 300.0) -> list[float]:
    """Saca None, ceros, precios de relleno ($1, $123) y valores absurdos (menos de 1/4 o más de 4x la mediana)."""
    vals = []
    for p in precios or []:
        try:
            v = float(p)
        except (TypeError, ValueError):
            continue
        if v >= minimo_creible:
            vals.append(v)
    if len(vals) >= 3:
        med = statistics.median(vals)
        vals = [v for v in vals if med / 4 <= v <= med * 4]
    return vals


def valor_reventa(precios_comparables, minimo: int = 1,
                  minimo_creible: float = 300.0) -> tuple[float | None, int]:
    """(mediana, n). Devuelve (None, n) si hay menos de ``minimo`` comparables válidos.

    Con 1 o 2 comparables la mediana existe pero es de baja confianza: ``evaluar`` lo marca como riesgo
    cuando n < config["comparables_min"] (3 por defecto)."""
    vals = limpiar_precios(precios_comparables, minimo_creible)
    n = len(vals)
    if n == 0 or n < minimo:
        return None, n
    return round(float(statistics.median(vals)), 2), n


def confianza(n: int, comparables_min: int = 3) -> str:
    if n == 0:
        return "sin datos"
    if n < comparables_min:
        return "baja"
    if n < 2 * comparables_min:
        return "media"
    return "alta"
