"""Explicación en español (3 o 4 líneas), checklist de inspección y oferta sugerida."""

from __future__ import annotations

import math

from .config import DEFAULTS, permite_citar
from .ganancia import precio_maximo, valor_presuntivo_para
from .modelos import Anuncio, Evaluacion
from .normalizar import nombre_carro, normalizar
from .reparaciones import nombre_falla
from .textos import sin_citas


def _d(x: float | None) -> str:
    return "?" if x is None else f"${x:,.0f}"


def _nombre(a: Anuncio, citar: bool = True) -> str:
    partes = [str(a.anio) if a.anio else "", nombre_carro(a.marca, a.modelo), a.version or ""]
    nombre = " ".join(p for p in partes if p).strip()
    if nombre:
        return nombre
    if citar and a.titulo:
        return a.titulo.strip()[:60]
    return "Carro sin año ni modelo"


def _corto(senal: str) -> str:
    """Versión corta de una señal para la explicación: sin la cita «...» ni el paréntesis final."""
    s = senal.split(" «")[0].split(": «")[0]
    if " (" in s:
        s = s.split(" (")[0]
    s = s.rstrip(":").strip()
    return s[:1].lower() + s[1:]


def _motivado(ev: Evaluacion) -> bool:
    return any(s.startswith("Vendedor motivado") for s in ev.senales_positivas)


def _redondear_abajo(x: float, paso: int = 50) -> float:
    return float(math.floor(max(x, 0.0) / paso) * paso)


def tipo_subasta(a: Anuncio) -> str | None:
    """Qué tabla de tarifas usar: datos_extra["tipo_subasta"] ("copart", "iaa", "gobierno") o la fuente."""
    if not a.es_subasta:
        return None
    return str(a.datos_extra.get("tipo_subasta") or a.fuente or "") or None


def techo(a: Anuncio, ev: Evaluacion, config: dict | None = None) -> float | None:
    """Precio máximo que todavía deja la ganancia mínima (None si no hay valor de mercado)."""
    cfg = config or DEFAULTS
    if ev.valor_reventa is None:
        return None
    spv = valor_presuntivo_para(a.vendedor, a.es_subasta, ev.valor_reventa, cfg)
    return precio_maximo(ev.valor_reventa, ev.reparacion_estimada, cfg, a.es_subasta,
                         valor_presuntivo=spv, tipo_subasta=tipo_subasta(a))


def oferta(a: Anuncio, ev: Evaluacion, config: dict | None = None) -> float:
    """Oferta sugerida, redondeada hacia abajo a $50.

    - Descartado o sin precio (y no es subasta): 0. ``evaluar`` lo guarda como None.
    - Primera oferta = precio x 0.85 (0.80 si el vendedor está motivado), sin pasar del techo que mantiene
      la ganancia mínima. En subastas es directamente la puja máxima (el techo).
    """
    cfg = config or DEFAULTS
    if ev.descartado:
        return 0.0
    t = techo(a, ev, cfg)
    if t is not None and t <= 0:
        return 0.0
    if a.es_subasta and t is not None:
        return _redondear_abajo(t)
    if not a.precio:
        return 0.0          # sin precio no hay oferta: primero hay que pedir el precio
    desc = float(cfg.get("descuento_oferta_motivado" if _motivado(ev) else "descuento_oferta", 0.85))
    o = a.precio * desc
    if t is not None:
        o = min(o, t)
    return _redondear_abajo(o)


def checklist(a: Anuncio, ev: Evaluacion) -> list[str]:
    """Qué revisar en persona. Lo general va siempre; lo específico según fallas y riesgos."""
    a = normalizar(a)
    items = [
        "Inundación: olor a humedad o moho, óxido o barro bajo las alfombras y en los rieles de los asientos, "
        "línea de agua o barro en el maletero y en el hueco de la rueda de repuesto, faros empañados en el interior, "
        "corrosión en conectores bajo el tablero.",
        "Fugas: mirar el piso donde estaba estacionado y debajo del motor (aceite marrón/negro, refrigerante "
        "verde/naranja con olor dulce, transmisión rojo, dirección).",
        "Luces del tablero: con la llave en ON todas deben prenderse y apagarse al arrancar (si check engine o "
        "airbag nunca prende, pueden haber quitado el foco). Llevar escáner OBD2 y ver si borraron códigos "
        "hace poco (monitores 'not ready').",
        "A/C: que enfríe en menos de 2 minutos y que el compresor enganche.",
        "Título: azul de Texas (limpio), a nombre del vendedor (comparar con su licencia), sin gravamen (lien), "
        "y que el VIN del título coincida con el del tablero y el de la puerta.",
        "Arranque en frío (pedir que no lo calienten antes): humo, ruidos, ralentí estable.",
        "Prueba de manejo: cambios suaves, frenos sin vibrar ni jalar, dirección recta, ruidos al girar.",
        "Aceite y refrigerante: varilla sin aspecto de mayonesa y refrigerante sin aceite (junta de culata).",
    ]
    for f_clave in ev.fallas_detectadas:
        items.append(f"Confirmar la falla '{nombre_falla(f_clave).lower()}' y que sea solo eso (pedir que la muestre).")
    if a.transmision == "manual":
        items.append("Embrague: que no patine (3ra a bajas vueltas y acelerar) y que el pedal no quede muy alto.")
    if any(r.startswith("No arranca") for r in ev.senales_riesgo):
        items.append("No arranca: llevar batería cargada o cables y escáner; acordar la grúa antes de pagar.")
    if any(r.startswith("Olor a humedad") for r in ev.senales_riesgo):
        items.append("Humedad mencionada: levantar alfombras y revisar debajo de los asientos antes de nada.")
    if any(r.startswith("Millaje alto") for r in ev.senales_riesgo):
        items.append("Millaje alto: pedir historial de mantenimiento (correa de distribución, aceite).")
    if not a.vin:
        items.append("Pedir el VIN antes de ir y revisarlo (recalls en NHTSA, historial en vehiclehistory.gov / NMVTIS).")
    if ev.recalls:
        items.append(f"Recalls abiertos: {len(ev.recalls)} (se arreglan gratis en el dealer; preguntar si ya se hicieron).")
    if a.es_subasta:
        items.append("Subasta: revisar fotos de todos los ángulos, el reporte de condición y si exige licencia o bróker.")
    return items


def explicar(a: Anuncio, ev: Evaluacion, config: dict | None = None) -> str:
    """3 o 4 líneas: veredicto, por qué, qué revisar en persona y cuánto ofrecer."""
    cfg = config or DEFAULTS
    a = normalizar(a)
    citar = permite_citar(a.fuente, cfg)
    gmin = float(cfg.get("ganancia_min", 800))
    alerta = int(cfg.get("puntaje_alerta_min", 70))
    comp_min = int(cfg.get("comparables_min", 3))
    nombre = _nombre(a, citar)
    # Con fuentes "solo_evaluacion" (Marketcheck) no se repite el precio del anuncio en lo que se guarda.
    a_precio = f" a {_d(a.precio)}" if citar else ""
    lineas = []

    if ev.descartado:
        motivos = "; ".join(_corto(m) for m in ev.motivos_descarte[:2])
        lineas.append(f"NO: {nombre}{a_precio} queda descartado: {motivos}.")
        extra = [_corto(m) for m in ev.motivos_descarte[2:4]]
        if extra:
            lineas.append("Además: " + "; ".join(extra) + ".")
        else:
            lineas.append("Es una regla dura: aunque el precio tiente, el riesgo de perder la plata es alto.")
        lineas.append("No vale la pena ir a verlo.")
        return _final(lineas, citar)

    if ev.valor_reventa is None:
        base_valor = "sin valor de mercado"
    elif ev.n_comparables < comp_min:
        plural = "comparable" if ev.n_comparables == 1 else "comparables"
        base_valor = (f"reventa ~{_d(ev.valor_reventa)} con solo {ev.n_comparables} {plural}: "
                      f"valor poco confiable, buscá más precios antes de ir")
    else:
        base_valor = f"reventa ~{_d(ev.valor_reventa)} con {ev.n_comparables} comparables"
    if a.precio is None and not a.es_subasta:
        lineas.append(f"DUDOSO: {nombre} sin precio en el anuncio: pedí el precio antes de ir; sin eso no hay "
                      f"ganancia ni oferta ({base_valor}). Puntaje {ev.puntaje}/100.")
    elif ev.ganancia is None:
        lineas.append(f"DUDOSO: {nombre}{a_precio}; no se puede calcular la ganancia ({base_valor}). "
                      f"Puntaje {ev.puntaje}/100.")
    elif ev.ganancia >= gmin and ev.puntaje >= alerta:
        lineas.append(f"SÍ: {nombre}{a_precio} deja ~{_d(ev.ganancia)} de ganancia ({base_valor}, "
                      f"reparación ~{_d(ev.reparacion_estimada)}). Puntaje {ev.puntaje}/100.")
    elif ev.ganancia >= gmin:
        lineas.append(f"TAL VEZ: {nombre}{a_precio} deja ~{_d(ev.ganancia)} ({base_valor}, reparación "
                      f"~{_d(ev.reparacion_estimada)}), pero tiene riesgos. Puntaje {ev.puntaje}/100.")
    else:
        lineas.append(f"NO conviene: {nombre}{a_precio} deja ~{_d(ev.ganancia)}, menos que el mínimo de "
                      f"{_d(gmin)} ({base_valor}, reparación ~{_d(ev.reparacion_estimada)}).")

    a_favor = [_corto(s) for s in ev.senales_positivas[:3]]
    en_contra = [_corto(s) for s in ev.senales_riesgo[:3]]
    por_que = []
    if a_favor:
        por_que.append("A favor: " + "; ".join(a_favor) + ".")
    if en_contra:
        por_que.append("En contra: " + "; ".join(en_contra) + ".")
    lineas.append(" ".join(por_que) or "Sin señales claras a favor ni en contra en el texto.")

    revisar = []
    if ev.fallas_detectadas:
        revisar.append("que la falla sea solo " + ", ".join(nombre_falla(f).lower() for f in ev.fallas_detectadas[:3]))
    revisar.append("humedad o barro bajo alfombras")
    revisar.append("luces del tablero y A/C")
    revisar.append("título azul a nombre del vendedor con el mismo VIN")
    lineas.append("Revisar en persona: " + "; ".join(revisar) + ".")

    o = ev.oferta_sugerida if ev.oferta_sugerida is not None else oferta(a, ev, cfg)
    t = techo(a, ev, cfg)
    if a.precio is None and not a.es_subasta:
        ref = (f" Como referencia, para dejar {_d(gmin)} de ganancia no debería costar más de {_d(t)}."
               if t else "")
        lineas.append("Pedí el precio (y el VIN) antes de hacer cualquier oferta." + ref)
    elif a.es_subasta and t is not None:
        lineas.append(f"Pujar como máximo {_d(o)} (con tarifas e impuesto incluidos queda la ganancia mínima).")
    elif o and t is not None:
        lineas.append(f"Ofrecer {_d(o)} y no pasar de {_d(max(t, 0))} para mantener {_d(gmin)} de ganancia.")
    elif o:
        lineas.append(f"Ofrecer {_d(o)} (sin valor de mercado no hay techo calculado: buscar comparables antes).")
    else:
        lineas.append("Al precio que sea razonable no deja la ganancia mínima: solo si lo regalan.")
    return _final(lineas[:4], citar)


def _final(lineas: list[str], citar: bool) -> str:
    texto = "\n".join(lineas)
    return texto if citar else "\n".join(sin_citas(l) for l in texto.split("\n"))
