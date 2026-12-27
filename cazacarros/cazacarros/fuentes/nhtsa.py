"""NHTSA: decodificador de VIN (vPIC), recalls y quejas por marca/modelo/año. APIs públicas y gratuitas, sin clave.

Documentación oficial:
- vPIC (VIN):            https://vpic.nhtsa.dot.gov/api/  -> /api/vehicles/DecodeVinValues/{VIN}?format=json
- Recalls y quejas:      https://www.nhtsa.gov/nhtsa-datasets-and-apis
    https://api.nhtsa.gov/recalls/recallsByVehicle?make=..&model=..&modelYear=..
    https://api.nhtsa.gov/complaints/complaintsByVehicle?make=..&model=..&modelYear=..

Nota: la API pública da los recalls del modelo y año, no si ESE VIN ya fue reparado. Para saber si un recall
sigue abierto en un carro concreto, el usuario lo confirma en https://www.nhtsa.gov/recalls con el VIN.
Ninguna función de este módulo lanza excepción por errores de red: devuelven {"error": ...} o [] y lo anotan en
`ultimo_error`.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime

from . import _red
from ._texto import normalizar_carroceria, normalizar_transmision

log = logging.getLogger(__name__)

URL_VPIC = "https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{vin}"
URL_RECALLS = "https://api.nhtsa.gov/recalls/recallsByVehicle"
URL_QUEJAS = "https://api.nhtsa.gov/complaints/complaintsByVehicle"

ultimo_error: str | None = None
_cache: dict[tuple, object] = {}

# ---------------------------------------------------------------------------
# Validación de VIN (ISO 3779 / 49 CFR 565)
# ---------------------------------------------------------------------------
_VALORES = {**{str(d): d for d in range(10)},
            "A": 1, "B": 2, "C": 3, "D": 4, "E": 5, "F": 6, "G": 7, "H": 8,
            "J": 1, "K": 2, "L": 3, "M": 4, "N": 5, "P": 7, "R": 9,
            "S": 2, "T": 3, "U": 4, "V": 5, "W": 6, "X": 7, "Y": 8, "Z": 9}
_PESOS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]


def limpiar_vin(vin: str | None) -> str:
    return re.sub(r"[\s\-]", "", (vin or "")).upper()


def digito_verificador(vin: str) -> str:
    """Calcula el dígito verificador (posición 9) de un VIN de 17 caracteres válidos."""
    total = sum(_VALORES[c] * p for c, p in zip(vin, _PESOS, strict=True))
    resto = total % 11
    return "X" if resto == 10 else str(resto)


def validar_vin(vin: str | None) -> tuple[bool, str]:
    """(True, "") si el VIN es válido; si no, (False, motivo en español)."""
    v = limpiar_vin(vin)
    if not v:
        return False, "VIN vacío"
    if len(v) != 17:
        return False, f"el VIN debe tener 17 caracteres y tiene {len(v)}"
    prohibidas = sorted(set(c for c in v if c in "IOQ"))
    if prohibidas:
        return False, f"el VIN no puede llevar las letras {', '.join(prohibidas)} (se confunden con 1 y 0)"
    raros = sorted(set(c for c in v if c not in _VALORES))
    if raros:
        return False, f"caracteres no válidos en el VIN: {''.join(raros)}"
    esperado = digito_verificador(v)
    if v[8] != esperado:
        return False, f"dígito verificador no coincide (posición 9 es {v[8]}, debería ser {esperado}): VIN mal copiado o alterado"
    return True, ""


def vin_valido(vin: str | None) -> bool:
    return validar_vin(vin)[0]


# ---------------------------------------------------------------------------
# Decodificar VIN
# ---------------------------------------------------------------------------
_CAMPOS_VPIC = {
    "ModelYear": "anio", "Make": "marca", "Model": "modelo", "Trim": "version", "Series": "serie",
    "BodyClass": "carroceria_nhtsa", "Doors": "puertas", "DriveType": "traccion",
    "TransmissionStyle": "transmision_nhtsa", "TransmissionSpeeds": "velocidades",
    "DisplacementL": "motor_litros", "EngineCylinders": "cilindros", "FuelTypePrimary": "combustible",
    "Manufacturer": "fabricante", "PlantCountry": "pais_planta", "PlantCity": "ciudad_planta",
    "VehicleType": "tipo_vehiculo", "ErrorCode": "codigo_error", "ErrorText": "texto_error",
}


def _limpiar_resultado_vpic(r: dict) -> dict:
    return {k: v for k, v in r.items() if v not in (None, "", "Not Applicable")}


def interpretar_vpic(datos: dict, vin: str) -> dict:
    """Convierte la respuesta de DecodeVinValues a un dict en español (función pura, se prueba sin red)."""
    resultados = datos.get("Results") or []
    r = resultados[0] if resultados else {}
    salida: dict = {"vin": vin, "fuente": "nhtsa_vpic"}
    for original, nuevo in _CAMPOS_VPIC.items():
        valor = r.get(original)
        if valor not in (None, "", "Not Applicable"):
            salida[nuevo] = valor
    if "anio" in salida:
        try:
            salida["anio"] = int(salida["anio"])
        except ValueError:
            pass
    if "marca" in salida:
        salida["marca"] = str(salida["marca"]).title()
    salida["carroceria"] = normalizar_carroceria(salida.get("carroceria_nhtsa"))
    salida["transmision"] = normalizar_transmision(salida.get("transmision_nhtsa"))
    codigos = str(r.get("ErrorCode", "") or "")
    # ErrorCode "0" = decodificado sin problemas. Otros códigos = VIN incompleto, dígito mal, etc.
    salida["decodificado_ok"] = codigos.strip() == "0"
    salida["crudo"] = _limpiar_resultado_vpic(r)
    return salida


def decodificar_vin(vin: str, modelo_anio: int | None = None) -> dict:
    """Decodifica un VIN con vPIC. Devuelve dict con anio, marca, modelo, version, carroceria, transmision, ...

    Si el formato es inválido no llama a la red y devuelve {"vin", "valido": False, "error"}.
    Si solo falla el dígito verificador igual consulta (puede ser un error de tipeo) pero lo marca.
    """
    global ultimo_error
    v = limpiar_vin(vin)
    valido, motivo = validar_vin(v)
    if not valido and not motivo.startswith("dígito verificador"):
        return {"vin": v, "valido": False, "error": motivo}
    clave = ("vin", v, modelo_anio)
    if clave in _cache:
        return dict(_cache[clave])  # type: ignore[arg-type]
    params = {"format": "json"}
    if modelo_anio:
        params["modelyear"] = str(modelo_anio)
    try:
        datos = _red.pedir_json(URL_VPIC.format(vin=v), params=params)
    except _red.ErrorFuente as e:
        ultimo_error = str(e)
        log.warning("NHTSA vPIC falló: %s", e)
        return {"vin": v, "valido": valido, "error": str(e)}
    salida = interpretar_vpic(datos, v)
    salida["valido"] = valido
    if not valido:
        salida["advertencia"] = motivo
    _cache[clave] = dict(salida)
    return salida


# ---------------------------------------------------------------------------
# Recalls y quejas
# ---------------------------------------------------------------------------
def _fecha_iso(texto: str | None, orden: str) -> str | None:
    """NHTSA mezcla formatos: recalls vienen DD/MM/YYYY y quejas MM/DD/YYYY. Si un número > 12 lo aclara."""
    if not texto:
        return None
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", texto.strip())
    if not m:
        return texto
    a, b, anio = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if orden == "dmy":
        dia, mes = a, b
    else:
        mes, dia = a, b
    if mes > 12 and dia <= 12:
        dia, mes = mes, dia
    try:
        return datetime(anio, mes, dia).date().isoformat()
    except ValueError:
        return texto


def interpretar_recalls(datos: dict) -> list[dict]:
    salida = []
    for r in datos.get("results") or datos.get("Results") or []:
        salida.append({
            "campania": r.get("NHTSACampaignNumber"),
            "fecha": _fecha_iso(r.get("ReportReceivedDate"), "dmy"),
            "fabricante": r.get("Manufacturer"),
            "componente": r.get("Component"),
            "resumen": r.get("Summary"),
            "consecuencia": r.get("Consequence"),
            "remedio": r.get("Remedy"),
            "notas": r.get("Notes"),
            "no_manejar": bool(r.get("parkIt")),
            "estacionar_afuera": bool(r.get("parkOutSide")),
            # Recalls de equipo/repuestos (campaña con E) no afectan al carro de fábrica.
            "es_de_equipo": bool(re.match(r"^\d{2}E", str(r.get("NHTSACampaignNumber") or ""))),
        })
    return salida


def interpretar_quejas(datos: dict) -> list[dict]:
    salida = []
    for q in datos.get("results") or datos.get("Results") or []:
        comps = q.get("components") or ""
        salida.append({
            "odi": q.get("odiNumber"),
            "fecha": _fecha_iso(q.get("dateComplaintFiled"), "mdy"),
            "fecha_incidente": _fecha_iso(q.get("dateOfIncident"), "mdy"),
            "componentes": [c.strip() for c in str(comps).split(",") if c.strip()],
            "resumen": q.get("summary"),
            "choque": bool(q.get("crash")),
            "incendio": bool(q.get("fire")),
            "heridos": int(q.get("numberOfInjuries") or 0),
            "muertes": int(q.get("numberOfDeaths") or 0),
        })
    return salida


def _consultar(url: str, marca: str, modelo: str, anio: int, tipo: str):
    global ultimo_error
    if not (marca and modelo and anio):
        return None
    clave = (tipo, marca.upper(), modelo.upper(), int(anio))
    if clave in _cache:
        return _cache[clave]
    params = {"make": marca.upper(), "model": modelo.upper(), "modelYear": int(anio)}
    try:
        datos = _red.pedir_json(url, params=params)
    except _red.ErrorFuente as e:
        # 400 = NHTSA no conoce esa combinación; no es un error grave
        ultimo_error = str(e)
        log.warning("NHTSA %s falló: %s", tipo, e)
        return None
    _cache[clave] = datos
    return datos


def recalls(marca: str, modelo: str, anio: int, incluir_equipo: bool = False) -> list[dict]:
    """Recalls de NHTSA para marca/modelo/año. Por defecto sin los de repuestos de otras marcas (campañas E)."""
    datos = _consultar(URL_RECALLS, marca, modelo, anio, "recalls")
    if not datos:
        return []
    lista = interpretar_recalls(datos)
    if not incluir_equipo:
        lista = [r for r in lista if not r["es_de_equipo"]]
    return lista


def quejas(marca: str, modelo: str, anio: int, limite: int | None = None) -> list[dict]:
    """Quejas de dueños registradas en NHTSA para marca/modelo/año (pueden ser miles)."""
    datos = _consultar(URL_QUEJAS, marca, modelo, anio, "quejas")
    if not datos:
        return []
    lista = interpretar_quejas(datos)
    return lista[:limite] if limite else lista


def resumen_quejas(lista: list[dict], top: int = 5) -> dict:
    """Cuenta quejas por componente: sirve para saber qué falla típica revisar en persona."""
    conteo: dict[str, int] = {}
    for q in lista:
        for c in q.get("componentes", []):
            conteo[c] = conteo.get(c, 0) + 1
    principales = sorted(conteo.items(), key=lambda x: (-x[1], x[0]))[:top]
    return {
        "total": len(lista),
        "por_componente": dict(principales),
        "choques": sum(1 for q in lista if q.get("choque")),
        "incendios": sum(1 for q in lista if q.get("incendio")),
    }


def limpiar_cache() -> None:
    _cache.clear()
