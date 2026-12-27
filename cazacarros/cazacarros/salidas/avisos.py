"""Avisos fijos que muestran el panel y la consola (ley de Texas, recalls por VIN, datos vencidos)."""
from __future__ import annotations

ENLACE_GDN = "https://texas.public.law/statutes/tex._transp._code_section_503.024"
TEXTO_GDN = ("En Texas, vender 5 o más autos en un año sin licencia de dealer (GDN) es ilegal "
             "(Transportation Code §503.024). Cada auto tiene que estar titulado a tu nombre antes de venderlo.")
ENLACE_RECALLS = "https://www.nhtsa.gov/recalls"
TEXTO_RECALLS = ("La API pública de recalls es por modelo y año, no por VIN: confirmá recalls abiertos del VIN en "
                 "https://www.nhtsa.gov/recalls")


def aviso_ventas(ventas_en_anio: int | None, anio: int | None = None) -> dict | None:
    """Amarillo ("atencion") con 3 ventas en el año, rojo ("critico") desde 4. None con menos."""
    if ventas_en_anio is None or ventas_en_anio < 3:
        return None
    n = int(ventas_en_anio)
    cuando = f"en {anio}" if anio else "este año"
    if n == 3:
        resumen = f"Llevás 3 ventas {cuando}: te queda 1 sin licencia de dealer."
        nivel = "atencion"
    elif n == 4:
        resumen = f"Llevás 4 ventas {cuando}: es el máximo sin licencia de dealer. La próxima sería ilegal."
        nivel = "critico"
    else:
        resumen = f"Llevás {n} ventas {cuando}: pasaste el máximo de 4 sin licencia de dealer."
        nivel = "critico"
    return {"nivel": nivel, "ventas": n, "resumen": resumen, "texto": TEXTO_GDN, "enlace": ENLACE_GDN}


def ventas_del_anio(base, anio: int | None = None) -> int | None:
    funcion = getattr(base, "ventas_en_anio", None)
    if not callable(funcion):
        return None
    try:
        return int(funcion(anio))
    except Exception:  # noqa: BLE001 (un aviso no debe romper el panel)
        return None
