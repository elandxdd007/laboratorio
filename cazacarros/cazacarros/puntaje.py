"""Puntaje 0-100 de una oportunidad.

Cinco componentes, cada uno de 0 a 1, multiplicados por su peso (``pesos_puntaje`` en la config,
se normalizan para que el total sea 100):

- ganancia (40):        0 si la ganancia es <= 0; 1 si llega al doble de ``ganancia_min``; lineal entre medio.
- precio_mercado (20):  precio / valor de reventa. 40 % del mercado o menos = 1; 100 % o más = 0.
- facilidad (15):       mitad por modelo fácil (lista editable), mitad por la dificultad máxima de las fallas
                        detectadas (sin fallas = 1, dificultad 5 = 0). Una falla grave multiplica todo por 0.2.
- riesgo (15):          arranca en 0.7; +0.06 por señal positiva; -0.15 por señal de riesgo
                        (-0.05 si es leve: falta VIN, año, millaje...; -0.4 si es una falla grave de motor o
                        transmisión). Entre 0 y 1.
- distancia (10):       hasta 10 millas = 1; en el borde del radio = 0; sin dato = 0.5.

Topes: descartado = 0. Si la ganancia no llega a ``ganancia_min`` (o no se puede calcular) el puntaje
no pasa de ``tope_puntaje_bajo_minimo`` (50). Con menos de ``comparables_min`` comparables (3) el valor
de reventa es poco confiable y el puntaje no pasa de ``tope_puntaje_pocos_comparables`` (69).
En ambos casos queda debajo del umbral de alerta (70).
"""

from __future__ import annotations

PESOS_DEFAULT = {"ganancia": 40, "precio_mercado": 20, "facilidad": 15, "riesgo": 15, "distancia": 10}
RIESGOS_LEVES = ("Sin VIN", "Sin millaje", "Sin año", "Sin precio", "Carrocería desconocida",
                 "Pocos comparables")


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def comp_ganancia(ganancia: float | None, ganancia_min: float) -> float:
    if ganancia is None or ganancia <= 0:
        return 0.0
    return _clamp(ganancia / (2 * max(ganancia_min, 1.0)))


def comp_precio_mercado(precio: float | None, valor: float | None) -> float:
    if not precio or not valor:
        return 0.0
    return _clamp((1.0 - precio / valor) / 0.6)


def comp_facilidad(fallas: list[dict], modelo_facil: bool) -> float:
    parte_modelo = 0.5 if modelo_facil else 0.2
    if fallas:
        dmax = max(int(f.get("dificultad", 3)) for f in fallas)
        parte_fallas = 0.5 * _clamp(1 - (dmax - 1) / 4)
    else:
        parte_fallas = 0.5
    total = parte_modelo + parte_fallas
    if any(f.get("grave") for f in fallas):
        total *= 0.2
    return _clamp(total)


RIESGOS_GRAVES = ("Falla grave",)


def _peso_riesgo(r: str) -> float:
    if r.startswith(RIESGOS_LEVES):
        return 0.05
    if r.startswith(RIESGOS_GRAVES):
        return 0.4
    return 0.15


def comp_riesgo(senales_positivas: list[str], senales_riesgo: list[str]) -> float:
    resta = sum(_peso_riesgo(r) for r in senales_riesgo)
    return _clamp(0.7 + 0.06 * len(senales_positivas) - resta)


def comp_distancia(distancia: float | None, radio: float) -> float:
    if distancia is None:
        return 0.5
    if distancia <= 10:
        return 1.0
    if distancia >= radio:
        return 0.0
    return _clamp(1 - (distancia - 10) / max(radio - 10, 1))


def puntuar(*, ganancia: float | None, precio: float | None, valor_reventa: float | None,
            fallas: list[dict], senales_positivas: list[str], senales_riesgo: list[str],
            distancia_millas: float | None, config: dict, modelo_facil: bool = False,
            descartado: bool = False, n_comparables: int | None = None) -> tuple[int, dict]:
    """(puntaje 0-100, desglose en puntos por componente). ``n_comparables`` activa el tope por
    pocos comparables (si no se pasa, no se aplica)."""
    pesos = {**PESOS_DEFAULT, **(config.get("pesos_puntaje") or {})}
    total_pesos = sum(float(v) for v in pesos.values()) or 1.0
    comps = {
        "ganancia": comp_ganancia(ganancia, float(config.get("ganancia_min", 800))),
        "precio_mercado": comp_precio_mercado(precio, valor_reventa),
        "facilidad": comp_facilidad(fallas, modelo_facil),
        "riesgo": comp_riesgo(senales_positivas, senales_riesgo),
        "distancia": comp_distancia(distancia_millas, float(config.get("radio_millas", 50))),
    }
    desglose = {k: round(comps[k] * float(pesos.get(k, 0)) / total_pesos * 100, 1) for k in comps}
    bruto = sum(desglose.values())
    puntaje = int(round(bruto))
    if descartado:
        desglose["tope"] = 0.0
        return 0, desglose
    gmin = float(config.get("ganancia_min", 800))
    if ganancia is None or ganancia < gmin:
        tope = float(config.get("tope_puntaje_bajo_minimo", 50))
        if puntaje > tope:
            desglose["tope"] = tope
            puntaje = int(tope)
    if n_comparables is not None and n_comparables < int(config.get("comparables_min", 3)):
        tope = float(config.get("tope_puntaje_pocos_comparables", 69))
        if puntaje > tope:
            desglose["tope"] = tope
            puntaje = int(tope)
    return max(0, min(100, puntaje)), desglose
