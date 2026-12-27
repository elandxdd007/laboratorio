"""
Flujo completo de cazacarros, usado por la consola (`cli.py`) y por el panel:

    fuentes -> normalizar -> deduplicar -> guardar -> evaluar -> guardar evaluación -> alertar

También carga los anuncios de demostración (sin claves ni internet) para ver el panel con datos.
Las piezas del núcleo se importan al usarlas, para que la consola arranque aunque falte alguna.
"""
from __future__ import annotations

import contextlib
import json
from datetime import datetime, timedelta
from pathlib import Path

from . import alertas, filas

DEMO = Path(__file__).with_name("demo") / "anuncios_demo.json"
FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"


def _cfg(config: dict, clave: str, defecto):
    v = config.get(clave) if isinstance(config, dict) else None
    return defecto if v is None else v


def abrir_base(config: dict):
    """Abre la base con la política de retención por fuente de la config (Marketcheck, eBay...)."""
    from ..db import Base
    if hasattr(Base, "desde_config"):
        return Base.desde_config(config)
    return Base(str(_cfg(config, "db", "cazacarros.db")))


def contar_fuente(base, fuente: str) -> int:
    try:
        return len(base.listar(orden="puntaje", filtros={"fuente": fuente}))
    except TypeError:
        return sum(1 for f in base.listar() if str(filas.normalizar_fila(f)["anuncio"].get("fuente")) == fuente)


def limpiar_demo(base) -> int:
    """Borra los anuncios de la fuente "demo" (con su historial y evaluación). Las compras/ventas no se tocan."""
    return int(base.borrar_fuente("demo"))


def cerrar_base(base) -> None:
    cerrar = getattr(base, "cerrar", None) or getattr(base, "close", None)
    if callable(cerrar):
        try:
            cerrar()
        except Exception:  # noqa: BLE001 (cerrar nunca debe romper)
            pass


TIPOS_SUBASTA = ("copart", "iaa", "gobierno", "otra")


def procesar(anuncio, config: dict, secretos: dict, base, enriquecer: bool = True, comparables=None):
    """Normaliza, guarda, evalúa y guarda la evaluación de UN anuncio. Devuelve (anuncio, evaluacion).

    `comparables`: precios de carros parecidos cargados a mano (modo manual); reemplazan a los de la base."""
    from ..evaluar import evaluar
    from ..normalizar import normalizar

    anuncio = normalizar(anuncio)
    base.guardar_anuncio(anuncio)
    extra = {"comparables": [float(p) for p in comparables]} if comparables else {}
    ev = evaluar(anuncio, config, secretos, base=base, enriquecer=enriquecer, **extra)
    base.guardar_evaluacion(ev)
    return anuncio, ev


def marcar_subasta(anuncio, tipo: str | None, puja: float | None = None):
    """Marca un anuncio pegado a mano como subasta: se le cobran las tarifas de `[tarifas_subasta]` de su tipo.
    La puja actual, si se da, pasa a ser el precio."""
    tipo = tipo if tipo in TIPOS_SUBASTA else "otra"
    anuncio.es_subasta = True
    extra = dict(anuncio.datos_extra or {})
    extra["tipo_subasta"] = tipo
    if puja is not None:
        extra["puja_actual"] = float(puja)
        anuncio.precio = float(puja)
    anuncio.datos_extra = extra
    return anuncio


def evaluar_texto(texto: str, url: str | None, config: dict, secretos: dict, base, enriquecer: bool = True, *,
                  subasta: dict | None = None, comparables: list[float] | None = None):
    """Modo manual: texto pegado (y/o enlace) -> Anuncio -> evaluación guardada.

    `subasta`: {"tipo": "copart"|"iaa"|"gobierno"|"otra", "puja": float|None} si el usuario dice que es subasta.
    `comparables`: precios de carros parecidos que el usuario vio (o un valor de mercado a mano)."""
    from ..fuentes.manual import desde_texto

    anuncio = desde_texto(texto, url or None)
    if subasta:
        marcar_subasta(anuncio, subasta.get("tipo"), subasta.get("puja"))
    return procesar(anuncio, config, secretos, base, enriquecer=enriquecer, comparables=comparables)


def pasa_umbral(ev, config: dict) -> bool:
    if ev is None or alertas._get(ev, "descartado"):
        return False
    puntaje = alertas._get(ev, "puntaje") or 0
    ganancia = alertas._get(ev, "ganancia")
    return (puntaje >= float(_cfg(config, "puntaje_alerta_min", 70))
            and ganancia is not None and ganancia >= float(_cfg(config, "ganancia_min", 800)))


def estado_fuentes(secretos: dict) -> list[tuple[str, bool, str]]:
    from ..fuentes import todas

    salida = []
    for f in todas():
        try:
            ok, msg = f.disponible(secretos)
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"error al revisar: {type(e).__name__}"
        salida.append((getattr(f, "nombre", type(f).__name__), bool(ok), alertas._limpiar(msg, secretos)))
    return salida


def buscar(config: dict, secretos: dict, base, dry_run: bool = False, alertar: bool = True,
           enriquecer: bool = True, decir=print) -> dict:
    """Corre todas las fuentes disponibles. Devuelve un resumen con los resultados ordenados.

    Todo pasa dentro de una sesión de Marketcheck (caché de comparables y tope de llamadas de la búsqueda); al
    final, después de evaluar, `resumen["marketcheck"]` dice cuántas llamadas se gastaron."""
    try:
        from ..fuentes import marketcheck
        sesion = marketcheck.sesion(config)
    except Exception:  # noqa: BLE001 (sin el conector de Marketcheck se busca igual)
        marketcheck, sesion = None, contextlib.nullcontext()
    with sesion as s:
        resumen = _buscar_en_sesion(config, secretos, base, dry_run, alertar, enriquecer, decir)
        if marketcheck is not None and s is not None:
            try:
                resumen["marketcheck"] = marketcheck.informe_llamadas(s.resumen())
            except Exception:  # noqa: BLE001
                pass
    return resumen


def _buscar_en_sesion(config: dict, secretos: dict, base, dry_run: bool, alertar: bool, enriquecer: bool,
                      decir) -> dict:
    from ..duplicados import deduplicar
    from ..fuentes import todas
    from ..normalizar import normalizar

    resumen = {"fuentes": {}, "encontrados": 0, "unicos": 0, "evaluados": [], "alertas": [], "errores": [],
               "purgados": 0}
    # Lo que venció según los términos de su fuente (eBay > 6 h) se borra antes de volver a buscar.
    purgar = getattr(base, "purgar_vencidos", None)
    if callable(purgar):
        resumen["purgados"] = int(purgar() or 0)
    crudos = []
    for f in todas():
        nombre = getattr(f, "nombre", type(f).__name__)
        try:
            ok, msg = f.disponible(secretos)
        except Exception as e:  # noqa: BLE001
            ok, msg = False, f"error al revisar: {type(e).__name__}"
        if not ok:
            resumen["fuentes"][nombre] = f"no disponible: {alertas._limpiar(msg, secretos)}"
            continue
        try:
            encontrados = list(f.buscar(config, secretos) or [])
            resumen["fuentes"][nombre] = f"{len(encontrados)} anuncios"
            crudos.extend(encontrados)
        except Exception as e:  # noqa: BLE001 (una fuente caída no frena a las demás)
            m = alertas._limpiar(f"{nombre}: {type(e).__name__}: {e}", secretos)
            resumen["fuentes"][nombre] = f"error: {m}"
            resumen["errores"].append(m)
        decir(f"  {nombre}: {resumen['fuentes'][nombre]}")

    resumen["encontrados"] = len(crudos)
    unicos = deduplicar([normalizar(a) for a in crudos])
    resumen["unicos"] = len(unicos)

    registro = (alertas.RegistroAlertas(str(_cfg(config, "db", "cazacarros.db")), politica=getattr(base, "politica", None))
                if alertar else None)
    try:
        for a in unicos:
            try:
                a, ev = procesar(a, config, secretos, base, enriquecer=enriquecer)
            except Exception as e:  # noqa: BLE001
                m = alertas._limpiar(f"no se pudo evaluar {getattr(a, 'clave', '?')}: {type(e).__name__}: {e}",
                                     secretos)
                resumen["errores"].append(m)
                continue
            resumen["evaluados"].append((a, ev))
            if alertar and pasa_umbral(ev, config):
                for m in alertas.enviar(a, ev, secretos, dry_run=dry_run, registro=registro):
                    resumen["alertas"].append(m)
    finally:
        if registro is not None:
            registro.cerrar()
    resumen["evaluados"].sort(key=lambda t: -(alertas._get(t[1], "puntaje") or 0))
    return resumen


# ----------------------------------------------------------------------------- demo

def base_vacia(base) -> bool:
    try:
        return len(list(base.listar())) == 0
    except TypeError:
        return len(list(base.listar(orden="puntaje", filtros={}))) == 0


def cargar_demo(config: dict, base, ruta: Path | None = None, decir=print) -> int:
    """Carga los anuncios ficticios de demostración. Sin internet: no consulta NHTSA ni Marketcheck."""
    from ..fuentes.manual import desde_texto
    from ..normalizar import normalizar
    from ..evaluar import evaluar

    datos = json.loads(Path(ruta or DEMO).read_text(encoding="utf-8"))
    ahora = datetime.now()
    sin_secretos: dict = {}
    # Primero los comparables (carros "de mercado"), así la mediana de la zona ya existe al evaluar los baratos.
    datos.sort(key=lambda d: 0 if d.get("comparable") else 1)
    n = 0
    for d in datos:
        a = desde_texto(d["texto"], d.get("url"))
        a.fuente = "demo"
        a.id_fuente = d["id"]
        for campo in ("titulo", "precio", "anio", "marca", "modelo", "version", "millaje", "transmision",
                      "carroceria", "distancia_millas", "dias_publicado", "estado_titulo", "vendedor", "zip"):
            if campo in d:
                setattr(a, campo, d[campo])
        a.url = None  # anuncios inventados: sin enlace
        a = normalizar(a)
        for campo in ("transmision", "carroceria", "estado_titulo"):
            if campo in d:  # lo que dice el archivo de demo manda sobre lo que se dedujo del texto
                setattr(a, campo, d[campo])
        # historial de precios: versiones anteriores con fecha vieja
        for h in d.get("historial", []):
            precio_final = a.precio
            a.precio = float(h["precio"])
            a.fecha_visto = (ahora - timedelta(days=int(h["dias_atras"]))).isoformat(timespec="seconds")
            base.guardar_anuncio(a)
            a.precio = precio_final
        a.fecha_visto = ahora.isoformat(timespec="seconds")
        base.guardar_anuncio(a)
        ev = evaluar(a, config, sin_secretos, base=base, enriquecer=False)
        base.guardar_evaluacion(ev)
        n += 1
    n += _cargar_fixtures(config, base, ahora)
    decir(f"Demo: {n} anuncios ficticios cargados (fuente \"demo\").")
    return n


def _cargar_fixtures(config: dict, base, ahora: datetime, carpeta: Path | None = None) -> int:
    """Suma los ejemplos de Marketcheck y eBay de tests/fixtures (si están: el .exe no los trae).

    Son respuestas inventadas con el formato de la documentación oficial: se pasan por el mismo conversor que
    usan las fuentes reales, pero se marcan como \"demo\" y sin enlaces ni fotos (los dominios son de ejemplo).
    """
    from ..evaluar import evaluar
    from ..normalizar import normalizar

    carpeta = carpeta or FIXTURES
    lotes = []
    try:
        from ..fuentes import ebay, marketcheck
        lotes = [("marketcheck_ejemplo.json", "listings", marketcheck.a_anuncio),
                 ("ebay_ejemplo.json", "itemSummaries", ebay.a_anuncio)]
    except ImportError:
        return 0
    n = 0
    for archivo, campo, convertir in lotes:
        ruta = carpeta / archivo
        if not ruta.exists():
            continue
        try:
            items = json.loads(ruta.read_text(encoding="utf-8")).get(campo) or []
        except (OSError, ValueError):
            continue
        for item in items:
            try:
                a = convertir(item)
            except Exception:  # noqa: BLE001 (un ejemplo raro no frena la demo)
                continue
            origen = a.fuente
            a.fuente, a.id_fuente = "demo", f"{origen}-{a.id_fuente}"[:80]
            a.url, a.fotos = None, []
            a.fecha_visto = ahora.isoformat(timespec="seconds")
            a = normalizar(a)
            base.guardar_anuncio(a)
            base.guardar_evaluacion(evaluar(a, config, {}, base=base, enriquecer=False))
            n += 1
    return n


def filas_de_base(base) -> list[dict]:
    try:
        crudas = base.listar(orden="puntaje", filtros={})
    except TypeError:
        crudas = base.listar()
    return filas.ordenar([filas.normalizar_fila(f) for f in crudas])
