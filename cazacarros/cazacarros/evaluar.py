"""Evaluación completa de un anuncio: une normalización, reglas, fallas, valor, ganancia,
puntaje y explicación.

    ev = evaluar(anuncio, config, secretos)                     # usa fuentes.comparables y NHTSA si están
    ev = evaluar(anuncio, config, {}, comparables=[3500, ...])  # sin red (pruebas, modo manual)

Si se pasa ``base``, guarda el anuncio (y su historial de precio) y la evaluación.
"""

from __future__ import annotations

import logging
import os

from .config import permite_citar
from .db import Base
from .duplicados import deduplicar
from .explicacion import checklist, explicar, oferta, tipo_subasta
from .ganancia import calcular, valor_presuntivo_para
from .modelos import Anuncio, Evaluacion
from .normalizar import normalizar, normalizar_carroceria
from .puntaje import puntuar
from .reglas import descartes, es_modelo_facil, senales
from .reparaciones import detectar_fallas, estimar_con_config
from .valor import confianza, valor_reventa

log = logging.getLogger(__name__)


def _buscar(d: dict, *claves):
    for c in claves:
        if c in d and d[c] not in (None, "", "Not Applicable", 0):
            return d[c]
    return None


def _enriquecer_con_vin(a: Anuncio) -> tuple[Anuncio, dict, list[dict]]:
    """Decodifica el VIN y consulta recalls con el módulo de Cris 3. Si no está o falla, sigue sin eso."""
    try:
        from .fuentes import nhtsa  # noqa: WPS433 (import tardío a propósito)
    except Exception as e:  # el módulo puede no existir todavía
        return a, {"_error": f"nhtsa no disponible: {type(e).__name__}"}, []
    vin_dec: dict = {}
    recalls: list[dict] = []
    try:
        vin_dec = dict(nhtsa.decodificar_vin(a.vin) or {})
    except Exception as e:
        vin_dec = {"_error": f"no se pudo decodificar el VIN: {type(e).__name__}"}
    anio = _buscar(vin_dec, "anio", "ModelYear", "model_year", "year")
    marca = _buscar(vin_dec, "marca", "Make", "make")
    modelo = _buscar(vin_dec, "modelo", "Model", "model")
    carroceria = _buscar(vin_dec, "carroceria", "BodyClass", "body_class")
    try:
        if not a.anio and anio:
            a.anio = int(anio)
    except (TypeError, ValueError):
        pass
    if not a.marca and marca:
        a.marca = str(marca).title()
    if not a.modelo and modelo:
        a.modelo = str(modelo)
    if not a.carroceria and carroceria:
        a.carroceria = normalizar_carroceria(str(carroceria))
    if a.marca and a.modelo and a.anio:
        try:
            recalls = list(nhtsa.recalls(a.marca, a.modelo, a.anio) or [])
        except Exception as e:
            log.info("recalls no disponibles: %s", type(e).__name__)
    return a, vin_dec, recalls


class _VistaComparables:
    """Envuelve la Base para que ``fuentes.comparables`` (Cris 3) solo vea anuncios aptos como comparables:
    sin descartados por riesgo, sin títulos malos, sin Marketcheck guardado, sin eBay vencido y sin demo
    (salvo que el anuncio evaluado sea demo)."""

    def __init__(self, base, incluir_demo: bool, millaje: int | None = None, margen_millas: int | None = 40000):
        self._base = base
        self._incluir_demo = incluir_demo
        self._millaje = millaje
        self._margen_millas = margen_millas

    def listar(self, orden: str = "puntaje", filtros: dict | None = None):
        f = {**(filtros or {}), "para_comparables": True, "incluir_demo": self._incluir_demo,
             "incluir_descartados": True}
        return self._base.listar(orden=orden, filtros=f)

    def comparables(self, *args, **kw):
        kw.setdefault("incluir_demo", self._incluir_demo)
        kw.setdefault("millaje", self._millaje)          # filtra por millaje aunque quien llama no lo pase
        kw.setdefault("margen_millas", self._margen_millas)
        return self._base.comparables(*args, **kw)

    def __getattr__(self, nombre):
        return getattr(self._base, nombre)


def _comparables(a: Anuncio, config: dict, secretos: dict, base) -> list[float]:
    incluir_demo = (a.fuente or "").lower() == "demo"
    propia = None
    if base is None:
        ruta = config.get("db")
        if ruta and ruta != ":memory:" and os.path.exists(ruta):
            try:
                propia = base = Base.desde_config(config)
            except Exception as e:  # base vieja o corrupta: seguir sin comparables locales
                log.info("no se pudo abrir la base para comparables: %s", type(e).__name__)
    margen = int(config.get("margen_millaje_comparables", 40000))
    try:
        vista = _VistaComparables(base, incluir_demo, a.millaje, margen) if base is not None else None
        try:
            from .fuentes import comparables as mod
            try:
                precios = list(mod.comparables(a, config, secretos, base=vista) or [])
            except TypeError:
                precios = list(mod.comparables(a, config, secretos) or [])
            if precios:
                return precios
        except Exception as e:
            log.info("fuentes.comparables no disponible o falló: %s", type(e).__name__)
        if base is not None:
            return base.comparables(a.marca, a.modelo, a.anio, excluir_clave=a.clave, incluir_demo=incluir_demo,
                                    margen_anios=int(config.get("anios_comparables", 2)),
                                    millaje=a.millaje, margen_millas=margen)
        return []
    finally:
        if propia is not None:
            propia.cerrar()


def evaluar(a: Anuncio, config: dict, secretos: dict | None = None, base=None, enriquecer: bool = True,
            *, comparables: list[float] | None = None, valor_presuntivo: float | None = None) -> Evaluacion:
    """Evalúa un anuncio. ``comparables`` permite pasar los precios a mano (sin red).
    ``valor_presuntivo`` (SPV de Texas) si se conoce; si no, y la config lo pide, se aproxima con el valor de reventa."""
    secretos = secretos or {}
    n = normalizar(a)

    vin_dec: dict = {}
    recalls: list[dict] = []
    if n.vin and enriquecer:
        n, vin_dec, recalls = _enriquecer_con_vin(n)
        n = normalizar(n)

    precios = comparables if comparables is not None else _comparables(n, config, secretos, base)
    valor, n_comp = valor_reventa(precios, minimo=1, minimo_creible=float(config.get("precio_min_creible", 300)))

    citar = permite_citar(n.fuente, config)
    motivos = descartes(n, config, valor_mercado=valor, citar=citar)
    positivas, riesgo = senales(n, config, citar=citar)

    fallas = detectar_fallas(f"{n.titulo}\n{n.texto}", config.get("tabla_fallas"))
    reparacion = estimar_con_config(fallas, config)
    if reparacion > float(config.get("reparacion_max", 600)):
        nombres = ", ".join(f["nombre"].lower() for f in fallas[:3])
        motivos.append(f"Reparación estimada ${reparacion:,.0f} supera el máximo "
                       f"${float(config['reparacion_max']):,.0f} ({nombres})")
    if config.get("descartar_motor_transmision", True):
        for f in fallas:
            # motor/transmisión dañados ya los descarta reglas.py: no repetir el motivo
            if f["grave"] and f["clave"] not in ("motor_danado", "transmision_danada"):
                cita = f" «{f['evidencia']}»" if citar else ""
                motivos.append(f"Falla grave de motor: {f['nombre'].lower()}{cita}")

    comp_min = int(config.get("comparables_min", 3))
    if valor is None:
        riesgo.append("Sin comparables: no hay valor de mercado para calcular la ganancia")
    elif n_comp < comp_min:
        riesgo.append(f"Pocos comparables: el valor de reventa es poco confiable ({n_comp}; confianza "
                      f"{confianza(n_comp, comp_min)})")
    if recalls:
        riesgo.append(f"Recalls de NHTSA para este modelo: {len(recalls)} (verificar si están hechos)")

    if valor_presuntivo is None:
        valor_presuntivo = valor_presuntivo_para(n.vendedor, n.es_subasta, valor, config)
    ganancia, costos = calcular(valor, n.precio, reparacion, config, n.es_subasta, valor_presuntivo,
                                tipo_subasta=tipo_subasta(n))
    facil, _ = es_modelo_facil(n, config)
    descartado = bool(motivos)
    puntaje, desglose = puntuar(
        ganancia=ganancia, precio=n.precio, valor_reventa=valor, fallas=fallas,
        senales_positivas=positivas, senales_riesgo=riesgo, distancia_millas=n.distancia_millas,
        config=config, modelo_facil=facil, descartado=descartado, n_comparables=n_comp)

    ev = Evaluacion(
        clave=n.clave, descartado=descartado, motivos_descarte=motivos, senales_positivas=positivas,
        senales_riesgo=riesgo, fallas_detectadas=[f["clave"] for f in fallas],
        reparacion_estimada=reparacion, valor_reventa=valor, n_comparables=n_comp, costos=costos,
        ganancia=ganancia, puntaje=puntaje, desglose_puntaje=desglose, oferta_sugerida=None,
        explicacion="", checklist=[], recalls=recalls, vin_decodificado=vin_dec)
    # Sin precio (y sin ser subasta) no hay oferta numérica: None. Descartado: 0.
    ev.oferta_sugerida = None if (n.precio is None and not n.es_subasta) else oferta(n, ev, config)
    ev.checklist = checklist(n, ev)
    ev.explicacion = explicar(n, ev, config)

    if base is not None:
        base.guardar_anuncio(n)
        base.guardar_evaluacion(ev)
    return ev


def merece_alerta(ev: Evaluacion, config: dict) -> bool:
    """No descartado, ganancia >= ganancia_min y puntaje >= puntaje_alerta_min."""
    return (not ev.descartado and ev.ganancia is not None
            and ev.ganancia >= float(config.get("ganancia_min", 800))
            and ev.puntaje >= int(config.get("puntaje_alerta_min", 70)))


def evaluar_lote(anuncios: list[Anuncio], config: dict, secretos: dict | None = None, base=None,
                 enriquecer: bool = True) -> list[tuple[Anuncio, Evaluacion]]:
    """Deduplica, evalúa y ordena por puntaje (mayor primero). Un anuncio que falla no frena al resto."""
    salida = []
    for a in deduplicar(anuncios):
        try:
            ev = evaluar(a, config, secretos, base=base, enriquecer=enriquecer)
        except Exception:
            log.exception("no se pudo evaluar %s", a.clave)
            continue
        salida.append((normalizar(a), ev))
    salida.sort(key=lambda par: (par[1].puntaje, par[1].ganancia or -1e9), reverse=True)
    return salida
