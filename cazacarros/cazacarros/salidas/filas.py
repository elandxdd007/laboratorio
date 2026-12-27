"""
Convierte lo que devuelve la base (`Base.listar`, `historial_precios`, `transacciones`) a diccionarios simples
para el panel y la consola, y filtra la lista de oportunidades.

La base puede devolver tuplas (Anuncio, Evaluacion), dataclasses o diccionarios planos: acá se aceptan las tres
formas, así el panel no depende de los detalles internos de `db.py`.
"""
from __future__ import annotations

import dataclasses
import json

CAMPOS_ANUNCIO = (
    "fuente", "id_fuente", "url", "titulo", "texto", "precio", "anio", "marca", "modelo", "version", "millaje",
    "transmision", "carroceria", "vin", "zip", "distancia_millas", "dias_publicado", "fotos", "vendedor",
    "estado_titulo", "es_subasta", "fecha_visto", "datos_extra",
)
CAMPOS_EVALUACION = (
    "clave", "descartado", "motivos_descarte", "senales_positivas", "senales_riesgo", "fallas_detectadas",
    "reparacion_estimada", "valor_reventa", "n_comparables", "costos", "ganancia", "puntaje", "desglose_puntaje",
    "oferta_sugerida", "explicacion", "checklist", "recalls", "vin_decodificado",
)
_LISTAS = {"fotos", "motivos_descarte", "senales_positivas", "senales_riesgo", "fallas_detectadas", "checklist",
           "recalls"}
_DICTS = {"datos_extra", "costos", "desglose_puntaje", "vin_decodificado"}


def a_dict(obj) -> dict | None:
    if obj is None:
        return None
    if isinstance(obj, dict):
        return dict(obj)
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        d = dataclasses.asdict(obj)
        clave = getattr(obj, "clave", None)
        if clave is not None and "clave" not in d:
            d["clave"] = clave
        return d
    if hasattr(obj, "keys"):  # sqlite3.Row
        return {k: obj[k] for k in obj.keys()}
    if hasattr(obj, "__dict__"):
        return dict(vars(obj))
    return None


def _decodificar(campo: str, valor):
    if isinstance(valor, str) and (campo in _LISTAS or campo in _DICTS):
        try:
            return json.loads(valor)
        except ValueError:
            return [valor] if campo in _LISTAS else {}
    if valor is None and campo in _LISTAS:
        return []
    if valor is None and campo in _DICTS:
        return {}
    return valor


def _limpiar_json(valor):
    """Deja solo tipos serializables en JSON."""
    try:
        json.dumps(valor)
        return valor
    except (TypeError, ValueError):
        return json.loads(json.dumps(valor, default=str))


def normalizar_fila(fila) -> dict:
    """-> {"clave", "anuncio": {...}, "evaluacion": {...} | None}"""
    anuncio = evaluacion = None
    vencido = False
    if isinstance(fila, (tuple, list)):
        anuncio = a_dict(fila[0]) if len(fila) > 0 else None
        evaluacion = a_dict(fila[1]) if len(fila) > 1 else None
    else:
        d = a_dict(fila) or {}
        vencido = bool(d.get("vencido"))  # la base lo marca si la fuente vence (eBay > 6 h)
        if "anuncio" in d:
            anuncio = a_dict(d.get("anuncio"))
            evaluacion = a_dict(d.get("evaluacion"))
        else:
            anuncio = {k: d[k] for k in CAMPOS_ANUNCIO if k in d}
            ev = {k: d[k] for k in CAMPOS_EVALUACION if k in d}
            evaluacion = ev if any(k in ev for k in ("puntaje", "ganancia", "descartado", "explicacion")) else None
            if "clave" in d:
                anuncio["clave"] = d["clave"]
    anuncio = anuncio or {}
    for k in CAMPOS_ANUNCIO:
        anuncio[k] = _decodificar(k, anuncio.get(k))
    clave = anuncio.get("clave") or (evaluacion or {}).get("clave") or \
        f"{anuncio.get('fuente') or '?'}:{anuncio.get('id_fuente') or '?'}"
    anuncio["clave"] = clave
    if evaluacion is not None:
        for k in CAMPOS_EVALUACION:
            evaluacion[k] = _decodificar(k, evaluacion.get(k))
        evaluacion["descartado"] = bool(evaluacion.get("descartado"))
        evaluacion["clave"] = evaluacion.get("clave") or clave
    return _limpiar_json({"clave": clave, "anuncio": anuncio, "evaluacion": evaluacion, "vencido": vencido})


def normalizar_historial(historial) -> list[dict]:
    """-> [{"fecha": str, "precio": float}] ordenado por fecha."""
    salida = []
    for h in historial or []:
        if isinstance(h, (tuple, list)):
            # (fecha, precio) o (clave, fecha, precio): tomo el último número como precio
            fecha = next((str(x) for x in h if isinstance(x, str) and x[:2] in ("19", "20")), "")
            nums = [x for x in h if isinstance(x, (int, float)) and not isinstance(x, bool)]
            precio = nums[-1] if nums else None
        else:
            d = a_dict(h) or {}
            fecha = str(d.get("fecha") or d.get("fecha_visto") or d.get("visto") or "")
            precio = d.get("precio")
        if precio is None:
            continue
        salida.append({"fecha": fecha, "precio": float(precio)})
    salida.sort(key=lambda x: x["fecha"])
    return salida


def normalizar_transaccion(t) -> dict:
    if isinstance(t, (tuple, list)):
        campos = ("clave", "tipo", "monto", "fecha", "notas")
        # si viene con id al principio, lo salto
        if len(t) >= 6 and isinstance(t[0], int):
            t = t[1:]
        d = dict(zip(campos, t))
    else:
        d = a_dict(t) or {}
    return {
        "clave": str(d.get("clave") or ""),
        "tipo": str(d.get("tipo") or ""),
        "monto": float(d.get("monto") or 0),
        "fecha": str(d.get("fecha") or ""),
        "notas": str(d.get("notas") or ""),
    }


# ----------------------------------------------------------------------------- filtros

def _num(valor):
    if valor in (None, ""):
        return None
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def _si(valor) -> bool:
    return str(valor).lower() in ("1", "true", "si", "sí", "on", "yes")


def filtrar(filas: list[dict], params: dict) -> list[dict]:
    """Filtros del panel. `params`: puntaje_min, precio_max, ganancia_min, fuente, ocultar_descartados, manual,
    mostrar_vencidos (sin él, los anuncios vencidos, como los de eBay de más de 6 h, no se muestran)."""
    puntaje_min = _num(params.get("puntaje_min"))
    precio_max = _num(params.get("precio_max"))
    ganancia_min = _num(params.get("ganancia_min"))
    fuente = (params.get("fuente") or "").strip().lower()
    ocultar = _si(params.get("ocultar_descartados", ""))
    solo_manual = _si(params.get("manual", ""))
    mostrar_vencidos = _si(params.get("mostrar_vencidos", ""))

    salida = []
    for f in filas:
        a, ev = f["anuncio"], f.get("evaluacion") or {}
        if f.get("vencido") and not mostrar_vencidos:
            continue
        if ocultar and ev.get("descartado"):
            continue
        if puntaje_min is not None and (ev.get("puntaje") is None or ev["puntaje"] < puntaje_min):
            continue
        if precio_max is not None and (a.get("precio") is None or a["precio"] > precio_max):
            continue
        if ganancia_min is not None and (ev.get("ganancia") is None or ev["ganancia"] < ganancia_min):
            continue
        if fuente and str(a.get("fuente") or "").lower() != fuente:
            continue
        if solo_manual and a.get("transmision") != "manual":
            continue
        salida.append(f)
    return ordenar(salida)


def ordenar(filas: list[dict]) -> list[dict]:
    """Por puntaje (mayor primero); los descartados y los sin evaluar al final."""
    def llave(f):
        ev = f.get("evaluacion") or {}
        return (1 if ev.get("descartado") else 0, -(ev.get("puntaje") or -1), -(ev.get("ganancia") or -10**9))
    return sorted(filas, key=llave)


def resumen_transacciones(transacciones: list[dict], estimadas: dict[str, float | None]) -> list[dict]:
    """Por carro: compra, reparación, otros gastos, venta, ganancia real y la estimada por cazacarros."""
    por_clave: dict[str, dict] = {}
    for t in transacciones:
        r = por_clave.setdefault(t["clave"], {"clave": t["clave"], "compra": 0.0, "reparacion": 0.0,
                                              "otro": 0.0, "venta": 0.0, "vendido": False})
        tipo = t["tipo"] if t["tipo"] in ("compra", "reparacion", "otro", "venta") else "otro"
        r[tipo] += t["monto"]
        if tipo == "venta":
            r["vendido"] = True
    salida = []
    for clave, r in por_clave.items():
        r["ganancia_real"] = (r["venta"] - r["compra"] - r["reparacion"] - r["otro"]) if r["vendido"] else None
        r["ganancia_estimada"] = estimadas.get(clave)
        r["diferencia"] = (r["ganancia_real"] - r["ganancia_estimada"]
                           if r["ganancia_real"] is not None and r["ganancia_estimada"] is not None else None)
        salida.append(r)
    return sorted(salida, key=lambda x: x["clave"])
