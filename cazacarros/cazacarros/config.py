"""Configuración y secretos (ver CONTRATO.md, sección 2).

- ``cargar_config()`` lee ``config.toml`` (la config real del usuario, no se sube) o, si no existe,
  ``config.ejemplo.toml``, y completa lo que falte con los valores por defecto de abajo.
- ``cargar_secretos()`` lee SOLO variables de entorno y un ``.env`` opcional en la raíz del proyecto.
  Los secretos nunca se imprimen ni se guardan en la base; para mostrar qué hay configurado
  usá ``resumen_secretos()``, que solo dice sí/no.
"""

from __future__ import annotations

import copy
import os
import re
import tomllib
from pathlib import Path

PAQUETE = Path(__file__).resolve().parent
RAIZ = PAQUETE.parent

NOMBRES_SECRETOS = (
    "MARKETCHECK_API_KEY",
    "EBAY_CLIENT_ID",
    "EBAY_CLIENT_SECRET",
    "DISCORD_WEBHOOK_URL",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
)

# Valores por defecto. Los de Texas salen de docs/valores_texas.toml (Cris 1, leído 2026-12-27);
# lo marcado SIN CONFIRMAR allá sigue siendo provisorio acá.
DEFAULTS: dict = {
    "zip": "77001",
    "radio_millas": 50,
    "precio_max": 2500,
    "reparacion_max": 600,
    "ganancia_min": 800,
    "carrocerias": ["sedan", "cupe", "hatchback"],
    "descartar_motor_transmision": True,
    "impuesto_tx": 0.0625,
    # Texas cobra el 6.25 % sobre el mayor entre el precio y el 80 % del "standard presumptive
    # value" (SPV) en ventas entre particulares. Apagado por defecto: el SPV no viene en los anuncios.
    "usar_valor_presuntivo": True,
    "fraccion_valor_presuntivo": 0.80,
    # docs/valores_texas.toml (Cris 1): título 33 + registro 64.25 + procesamiento 4.75 + inspección 7.50
    # + emisiones 18.50 (Harris/Fort Bend), asumiendo registro vencido.
    "titulo_registro": 128.0,
    # docs/valores_texas.toml: porcentajes de Copart/IAA SIN CONFIRMAR (supuesto prudente 15 %).
    "tarifas_subasta": {
        "tramos": [],
        "porcentaje": 0.15,
        "fijo": 258.0,
        "copart": {"tramos": [], "porcentaje": 0.15, "fijo": 258.0},
        "iaa": {"tramos": [], "porcentaje": 0.15, "fijo": 0.0},
        "gobierno": {"tramos": [], "porcentaje": 0.15, "fijo": 0.0},
        # eBay Motors no cobra prima al comprador (las comisiones las paga el vendedor).
        "ebay": {"tramos": [], "porcentaje": 0.0, "fijo": 0.0},
    },
    "ventas_max_sin_licencia": 4,
    # Qué se guarda de cada fuente según sus términos (ver docs/FUENTES.md y db.py):
    # "completo", "solo_evaluacion" (Marketcheck §7.1: no guardar sus respuestas) o "6h" (eBay: no mostrar
    # datos de más de 6 h). Las fuentes que no aparecen usan "predeterminada".
    "retencion": {"predeterminada": "completo", "marketcheck": "solo_evaluacion", "ebay": "6h"},
    "pesos_puntaje": {
        "ganancia": 40,
        "precio_mercado": 20,
        "facilidad": 15,
        "riesgo": 15,
        "distancia": 10,
    },
    "puntaje_alerta_min": 70,
    "tope_puntaje_bajo_minimo": 50,
    "tope_puntaje_pocos_comparables": 69,
    "comparables_min": 3,
    "anios_comparables": 2,                 # comparables: año +- 2
    "margen_millaje_comparables": 40000,    # comparables: millaje +- 40,000 (si el anuncio tiene millaje)
    "factor_reventa": 1.0,
    "fraccion_precio_estafa": 0.25,
    "precio_min_creible": 300,
    "dias_motivado": 21,
    "millaje_alto": 200000,
    "reparacion_base": 50.0,
    "reparacion_imprevistos": 0.15,
    "tarifa_hora": 0.0,
    "descuento_oferta": 0.85,
    "descuento_oferta_motivado": 0.80,
    "db": "cazacarros.db",
    "tabla_fallas": "cazacarros/datos/fallas.csv",
    "modelos_faciles": "cazacarros/datos/modelos_faciles.csv",
}

_RUTAS = ("db", "tabla_fallas", "modelos_faciles")


def _fusionar(base: dict, encima: dict) -> dict:
    salida = copy.deepcopy(base)
    for k, v in encima.items():
        if isinstance(v, dict) and isinstance(salida.get(k), dict):
            salida[k] = _fusionar(salida[k], v)
        else:
            salida[k] = copy.deepcopy(v)
    return salida


def resolver_ruta(valor: str, raiz: Path = RAIZ) -> str:
    """Rutas relativas se interpretan desde la raíz del proyecto. ":memory:" se deja igual."""
    if valor == ":memory:":
        return valor
    p = Path(valor)
    if not p.is_absolute():
        p = raiz / p
    return str(p)


class ErrorConfig(ValueError):
    """La configuración no se pudo leer. El mensaje está en español y dice el archivo y la línea."""


def leer_toml(ruta: str | os.PathLike) -> dict:
    """Lee un TOML tolerando el BOM que agrega el Bloc de notas. Si el archivo está mal escrito,
    lanza ErrorConfig con un mensaje claro (archivo, línea y qué pasa)."""
    ruta = Path(ruta)
    try:
        texto = ruta.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise ErrorConfig(f"{ruta.name}: no está guardado como UTF-8 (byte {e.start}). "
                          "Abrilo y guardalo como 'UTF-8'.") from None
    try:
        return tomllib.loads(texto)
    except tomllib.TOMLDecodeError as e:
        linea = getattr(e, "lineno", None)
        detalle = getattr(e, "msg", None) or str(e)
        if linea is None:
            m = re.search(r"line (\d+)", str(e))
            linea = int(m.group(1)) if m else None
        renglon = ""
        if linea and 1 <= linea <= len(texto.splitlines()):
            renglon = f"\n  línea {linea}: {texto.splitlines()[linea - 1].strip()}"
        donde = f" en la línea {linea}" if linea else ""
        raise ErrorConfig(f"{ruta.name} tiene un error de formato{donde}: {detalle}.{renglon}\n"
                          "Revisá comillas, corchetes y que cada clave tenga '='. Las claves sueltas van antes "
                          "de las secciones [entre corchetes].") from None


def cargar_config(ruta: str | None = None) -> dict:
    """Lee la config TOML y completa con DEFAULTS.

    Orden: ``ruta`` si se pasa; si no ``config.toml``; si no ``config.ejemplo.toml``; si no, solo defaults.
    Agrega ``_origen`` con el archivo usado (o "defaults").
    """
    candidatos = [Path(ruta)] if ruta else [RAIZ / "config.toml", RAIZ / "config.ejemplo.toml"]
    leido: dict = {}
    origen = "defaults"
    for c in candidatos:
        if c.is_file():
            leido = leer_toml(c)
            origen = str(c)
            break
    else:
        if ruta:
            raise FileNotFoundError(f"No existe el archivo de configuración: {ruta}")
    config = _fusionar(DEFAULTS, leido)
    config["zip"] = str(config["zip"])
    config["carrocerias"] = [str(c).lower() for c in config["carrocerias"]]
    for clave in _RUTAS:
        config[clave] = resolver_ruta(str(config[clave]))
    config["_origen"] = origen
    return config


def _leer_env(ruta: Path) -> dict:
    """Parser mínimo de .env: CLAVE=valor, ignora comentarios y comillas externas."""
    datos: dict = {}
    if not ruta.is_file():
        return datos
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        if linea.lower().startswith("export "):
            linea = linea[7:].strip()
        clave, valor = linea.split("=", 1)
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        datos[clave.strip()] = valor
    return datos


def cargar_secretos(ruta_env: str | None = None) -> dict:
    """Devuelve {NOMBRE: valor} solo para los secretos conocidos que tengan valor.

    Las variables de entorno ganan sobre el .env. Nunca imprime nada.
    """
    archivo = _leer_env(Path(ruta_env) if ruta_env else RAIZ / ".env")
    secretos = {}
    for nombre in NOMBRES_SECRETOS:
        valor = os.environ.get(nombre) or archivo.get(nombre)
        if valor:
            secretos[nombre] = valor
    return secretos


def resumen_secretos(secretos: dict) -> dict[str, bool]:
    """Qué secretos están configurados (sí/no), sin mostrar valores. Seguro para imprimir."""
    return {nombre: bool(secretos.get(nombre)) for nombre in NOMBRES_SECRETOS}


def politica_retencion(fuente: str | None, config: dict | None = None) -> str:
    """Política de guardado de una fuente según ``config["retencion"]`` (o los defaults)."""
    r = {**DEFAULTS["retencion"], **{str(k).lower(): v for k, v in ((config or {}).get("retencion") or {}).items()}}
    return str(r.get(str(fuente or "").lower(), r.get("predeterminada", "completo"))).strip().lower()


def permite_citar(fuente: str | None, config: dict | None = None) -> bool:
    """¿Se pueden guardar/mostrar fragmentos del texto del anuncio? No con "solo_evaluacion" (Marketcheck)."""
    return politica_retencion(fuente, config) != "solo_evaluacion"
