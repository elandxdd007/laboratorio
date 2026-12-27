"""Ganancia neta estimada de comprar, arreglar y revender (CONTRATO.md, sección 4).

    ganancia = valor_reventa - precio - reparación
               - impuesto de Texas (6.25 %)
               - título y registro
               - tarifas de subasta (solo si es subasta)

Impuesto: Texas cobra el 6.25 % sobre el MAYOR entre el precio y el 80 % del "standard presumptive value"
(SPV) en ventas entre particulares (Comptroller de Texas; ver docs/FUENTES.md). No hay API pública del SPV,
así que, si ``usar_valor_presuntivo = true``, se aproxima con el valor de reventa estimado (supuesto
documentado por Cris 1 en docs/valores_texas.toml). No se aplica a compras a dealers ni en subastas.
"""

from __future__ import annotations


def _tabla_subasta(config: dict, tipo: str | None) -> dict:
    t = config.get("tarifas_subasta") or {}
    if not isinstance(t, dict):
        return {"fijo": float(t)}
    if tipo:
        clave = str(tipo).lower()
        alias = {"govdeals": "gobierno", "propertyroom": "gobierno", "publicsurplus": "gobierno", "iaai": "iaa",
                 "ebay_motors": "ebay", "ebaymotors": "ebay"}
        clave = alias.get(clave, clave)
        if isinstance(t.get(clave), dict):
            return t[clave]
    return t


def tarifa_subasta(precio: float, config: dict, tipo: str | None = None) -> float:
    """Tarifa de comprador: por tramos (si hay) o porcentaje del precio, más cargos fijos.

    ``tipo`` elige una subtabla de la config ("copart", "iaa", "gobierno"); si no hay, se usa la general."""
    t = _tabla_subasta(config, tipo)
    fijo = float(t.get("fijo", 0.0))
    porcentaje = float(t.get("porcentaje", t.get("porcentaje_sobre_tope", 0.0)))
    tramos = sorted((float(h), float(v)) for h, v in t.get("tramos", []) or [])
    for hasta, tarifa in tramos:
        if precio <= hasta:
            return round(tarifa + fijo, 2)
    return round(precio * porcentaje + fijo, 2)


def valor_presuntivo_para(vendedor: str | None, es_subasta: bool, valor_reventa: float | None,
                          config: dict) -> float | None:
    """SPV aproximado a usar para el impuesto, o None si la regla no aplica o está apagada."""
    if not config.get("usar_valor_presuntivo") or valor_reventa is None:
        return None
    if es_subasta or (vendedor or "").lower() == "dealer":
        return None
    return float(valor_reventa)


def base_impuesto(precio: float, config: dict, valor_presuntivo: float | None = None) -> float:
    if config.get("usar_valor_presuntivo") and valor_presuntivo:
        return max(precio, float(config.get("fraccion_valor_presuntivo", 0.80)) * float(valor_presuntivo))
    return precio


def costos(precio: float, config: dict, es_subasta: bool = False, valor_presuntivo: float | None = None,
           tipo_subasta: str | None = None) -> dict[str, float]:
    impuesto = round(base_impuesto(precio, config, valor_presuntivo) * float(config.get("impuesto_tx", 0.0625)), 2)
    return {
        "impuesto": impuesto,
        "titulo_registro": round(float(config.get("titulo_registro", 0.0)), 2),
        "tarifas_subasta": tarifa_subasta(precio, config, tipo_subasta) if es_subasta else 0.0,
    }


def calcular(valor: float | None, precio: float | None, reparacion: float, config: dict,
             es_subasta: bool = False, valor_presuntivo: float | None = None,
             tipo_subasta: str | None = None) -> tuple[float | None, dict]:
    """(ganancia, costos). Si falta el valor de reventa o el precio, la ganancia es None
    (los costos se calculan igual si hay precio)."""
    if precio is None:
        return None, {"impuesto": 0.0, "titulo_registro": float(config.get("titulo_registro", 0.0)),
                      "tarifas_subasta": 0.0}
    c = costos(float(precio), config, es_subasta, valor_presuntivo, tipo_subasta)
    if valor is None:
        return None, c
    valor_ajustado = float(valor) * float(config.get("factor_reventa", 1.0))
    g = valor_ajustado - float(precio) - float(reparacion) - sum(c.values())
    return round(g, 2), c


def precio_maximo(valor: float, reparacion: float, config: dict, es_subasta: bool = False,
                  ganancia_objetivo: float | None = None, valor_presuntivo: float | None = None,
                  tipo_subasta: str | None = None) -> float:
    """Precio más alto que todavía deja ``ganancia_objetivo`` (por defecto ganancia_min).

    Punto fijo: impuesto y tarifas dependen del precio, pero crecen más lento que él, así que converge."""
    objetivo = float(config.get("ganancia_min", 0) if ganancia_objetivo is None else ganancia_objetivo)
    valor_aj = float(valor) * float(config.get("factor_reventa", 1.0))
    p = valor_aj - reparacion - objetivo
    for _ in range(100):
        c = costos(max(p, 0.0), config, es_subasta, valor_presuntivo, tipo_subasta)
        nuevo = valor_aj - reparacion - objetivo - sum(c.values())
        if abs(nuevo - p) < 0.01:
            p = nuevo
            break
        p = nuevo
    return round(max(p, 0.0), 2)
