"""Base de datos SQLite: anuncios, historial de precios, evaluaciones y transacciones reales.

    from cazacarros.db import Base
    with Base("cazacarros.db") as base:
        base.guardar_anuncio(anuncio)          # si el precio cambió, lo anota en el historial
        base.guardar_evaluacion(evaluacion)
        base.listar(orden="puntaje", filtros={"puntaje_min": 60})

Nunca se guardan secretos. Las transacciones (compra/venta/reparación reales) sirven para comparar
la ganancia estimada con la real y ajustar la fórmula (``resultados()``).
"""

from __future__ import annotations

import copy
import json
import re
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path

from .modelos import Anuncio, Evaluacion, anuncio_desde_dict, evaluacion_desde_dict
from .textos import sin_citas

ESQUEMA = """
CREATE TABLE IF NOT EXISTS anuncios (
    clave TEXT PRIMARY KEY,
    fuente TEXT NOT NULL, id_fuente TEXT NOT NULL, url TEXT, titulo TEXT, texto TEXT,
    precio REAL, anio INTEGER, marca TEXT, modelo TEXT, version TEXT, millaje INTEGER,
    transmision TEXT, carroceria TEXT, vin TEXT, zip TEXT, distancia_millas REAL,
    dias_publicado INTEGER, fotos TEXT, vendedor TEXT, estado_titulo TEXT, es_subasta INTEGER,
    fecha_visto TEXT, datos_extra TEXT, primera_vez TEXT, ultima_vez TEXT
);
CREATE INDEX IF NOT EXISTS ix_anuncios_modelo ON anuncios (marca, modelo, anio);
CREATE INDEX IF NOT EXISTS ix_anuncios_vin ON anuncios (vin);
CREATE TABLE IF NOT EXISTS historial_precios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clave TEXT NOT NULL REFERENCES anuncios(clave),
    precio REAL NOT NULL,
    fecha TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_historial_clave ON historial_precios (clave, fecha);
CREATE TABLE IF NOT EXISTS evaluaciones (
    clave TEXT PRIMARY KEY REFERENCES anuncios(clave),
    fecha TEXT NOT NULL,
    descartado INTEGER NOT NULL,
    puntaje INTEGER NOT NULL,
    ganancia REAL,
    valor_reventa REAL,
    reparacion_estimada REAL,
    oferta_sugerida REAL,
    datos TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS transacciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    clave TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('compra', 'venta', 'reparacion', 'otro')),
    monto REAL NOT NULL,
    fecha TEXT NOT NULL,
    notas TEXT
);
"""

_COLUMNAS_ANUNCIO = (
    "clave", "fuente", "id_fuente", "url", "titulo", "texto", "precio", "anio", "marca", "modelo",
    "version", "millaje", "transmision", "carroceria", "vin", "zip", "distancia_millas",
    "dias_publicado", "fotos", "vendedor", "estado_titulo", "es_subasta", "fecha_visto", "datos_extra",
)
# Lo único que se guarda de un anuncio con política "solo_evaluacion" (ej. Marketcheck §7.1).
_COLUMNAS_SOLO_EVALUACION = ("clave", "fuente", "id_fuente", "url", "fecha_visto")
_ORDENES = {
    "puntaje": "COALESCE(e.puntaje, -1) DESC, e.ganancia DESC",
    "ganancia": "COALESCE(e.ganancia, -1e12) DESC",
    "precio": "a.precio IS NULL, a.precio ASC",
    "distancia": "a.distancia_millas IS NULL, a.distancia_millas ASC",
    "fecha": "a.ultima_vez DESC",
    "recientes": "a.primera_vez DESC",
}
TIPOS_TRANSACCION = ("compra", "venta", "reparacion", "otro")
TITULOS_MALOS = ("salvage", "rebuilt", "bonded", "sin_titulo")
RETENCION_DEFAULT = {"predeterminada": "completo", "marketcheck": "solo_evaluacion", "ebay": "6h"}
_RX_TTL = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(h|d)\s*$")


def _ahora() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _a_fecha_hora(texto: str | None) -> datetime | None:
    if not texto:
        return None
    try:
        dt = datetime.fromisoformat(str(texto).strip())
    except ValueError:
        return None
    # Sin zona horaria: es hora local de la PC (no UTC), si no un anuncio "recién visto" parecería horas más viejo.
    return dt if dt.tzinfo else dt.astimezone()


def normalizar_fecha(fecha: str | date | datetime | None) -> str:
    """Fecha de una transacción como AAAA-MM-DD. Acepta ISO (2026-12-27, 2026-12-27T10:00) o
    MM/DD/AAAA (formato de EE. UU.). Sin fecha: hoy (hora local)."""
    if fecha is None or fecha == "":
        return date.today().isoformat()
    if isinstance(fecha, datetime):
        return fecha.date().isoformat()
    if isinstance(fecha, date):
        return fecha.isoformat()
    t = str(fecha).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}", t):
        return date.fromisoformat(t[:10]).isoformat()
    try:
        return datetime.strptime(t, "%m/%d/%Y").date().isoformat()
    except ValueError:
        raise ValueError(f"fecha inválida {fecha!r}: usá AAAA-MM-DD") from None


def ttl_horas(politica: str) -> float | None:
    """Horas de vida de una política "6h" / "2d"; None si no vence."""
    m = _RX_TTL.match(str(politica or ""))
    if not m:
        return None
    n = float(m.group(1))
    return n * 24 if m.group(2) == "d" else n


class Base:
    """``retencion``: política por fuente (ver ``[retencion]`` en config.ejemplo.toml):
    "completo" (todo), "solo_evaluacion" (solo clave, url, fuente, fecha y nuestra Evaluacion) o
    "<N>h"/"<N>d" (se guarda, pero vence: ``listar`` lo marca ``vencido`` y ``purgar_vencidos`` lo borra).
    Si no se pasa, se usa la de config.DEFAULTS (Marketcheck solo_evaluacion, eBay 6h)."""

    def __init__(self, ruta: str = "cazacarros.db", retencion: dict | None = None):
        self.ruta = str(ruta)
        if self.ruta != ":memory:":
            Path(self.ruta).parent.mkdir(parents=True, exist_ok=True)
        self.retencion = {**RETENCION_DEFAULT, **{str(k).lower(): v for k, v in (retencion or {}).items()}}
        self.reloj = lambda: datetime.now(timezone.utc)   # reemplazable en pruebas
        self.con = sqlite3.connect(self.ruta)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA foreign_keys = ON")
        self.con.executescript(ESQUEMA)
        self.con.commit()

    @classmethod
    def desde_config(cls, config: dict) -> "Base":
        """Abre la base de ``config["db"]`` con la política ``config["retencion"]``."""
        return cls(str(config.get("db", "cazacarros.db")), retencion=config.get("retencion"))

    # --- ciclo de vida ---
    def cerrar(self) -> None:
        self.con.close()

    def __enter__(self) -> "Base":
        return self

    def __exit__(self, *exc) -> None:
        self.cerrar()

    # --- retención ---
    def politica(self, fuente: str | None) -> str:
        r = self.retencion
        return str(r.get(str(fuente or "").lower(), r.get("predeterminada", "completo"))).strip().lower()

    def esta_vencido(self, fuente: str | None, visto: str | None) -> bool:
        ttl = ttl_horas(self.politica(fuente))
        if ttl is None:
            return False
        dt = _a_fecha_hora(visto)
        if dt is None:
            return True     # sin fecha legible no se puede saber: se trata como vencido
        return (self.reloj() - dt).total_seconds() > ttl * 3600

    def purgar_vencidos(self) -> int:
        """Borra los anuncios vencidos según su política (ej. eBay > 6 h), con su historial y evaluación.
        Las transacciones reales no se tocan. Devuelve cuántos anuncios borró."""
        claves = [f["clave"] for f in self.con.execute("SELECT clave, fuente, ultima_vez FROM anuncios").fetchall()
                  if self.esta_vencido(f["fuente"], f["ultima_vez"])]
        return self._borrar_claves(claves)

    def borrar_fuente(self, fuente: str) -> int:
        """Borra todos los anuncios de una fuente (ej. "demo"), con su historial y evaluación.
        Las transacciones no se tocan. Devuelve cuántos anuncios borró."""
        claves = [f["clave"] for f in self.con.execute(
            "SELECT clave FROM anuncios WHERE lower(fuente) = lower(?)", (fuente,)).fetchall()]
        return self._borrar_claves(claves)

    def _borrar_claves(self, claves: list[str]) -> int:
        if not claves:
            return 0
        with self.con:
            for i in range(0, len(claves), 500):
                lote = claves[i:i + 500]
                marcas = ",".join("?" * len(lote))
                self.con.execute(f"DELETE FROM historial_precios WHERE clave IN ({marcas})", lote)
                self.con.execute(f"DELETE FROM evaluaciones WHERE clave IN ({marcas})", lote)
                self.con.execute(f"DELETE FROM anuncios WHERE clave IN ({marcas})", lote)
        return len(claves)

    # --- anuncios ---
    def guardar_anuncio(self, a: Anuncio) -> bool:
        """Inserta o actualiza el anuncio. Anota el precio en el historial si es nuevo o cambió.
        Devuelve True si el precio cambió (o es la primera vez que se ve).

        Con política "solo_evaluacion" guarda solo clave, fuente, id, url y fecha (sin texto, fotos,
        precio ni datos_extra) y no arma historial."""
        fecha = a.fecha_visto or _ahora()
        solo_eval = self.politica(a.fuente) == "solo_evaluacion"
        fila = {
            "clave": a.clave, "fuente": a.fuente, "id_fuente": a.id_fuente, "url": a.url,
            "titulo": a.titulo, "texto": a.texto, "precio": a.precio, "anio": a.anio, "marca": a.marca,
            "modelo": a.modelo, "version": a.version, "millaje": a.millaje, "transmision": a.transmision,
            "carroceria": a.carroceria, "vin": a.vin, "zip": a.zip, "distancia_millas": a.distancia_millas,
            "dias_publicado": a.dias_publicado, "fotos": json.dumps(a.fotos, ensure_ascii=False),
            "vendedor": a.vendedor, "estado_titulo": a.estado_titulo, "es_subasta": int(bool(a.es_subasta)),
            "fecha_visto": fecha, "datos_extra": json.dumps(a.datos_extra, ensure_ascii=False, default=str),
        }
        if solo_eval:
            fila = {c: (fila[c] if c in _COLUMNAS_SOLO_EVALUACION else None) for c in _COLUMNAS_ANUNCIO}
            fila.update({"titulo": "", "texto": "", "fotos": "[]", "datos_extra": "{}", "es_subasta": 0})
        with self.con:
            existe = self.con.execute("SELECT 1 FROM anuncios WHERE clave = ?", (a.clave,)).fetchone()
            if existe:
                sets = ", ".join(f"{c} = :{c}" for c in _COLUMNAS_ANUNCIO if c != "clave")
                self.con.execute(f"UPDATE anuncios SET {sets}, ultima_vez = :fecha_visto WHERE clave = :clave", fila)
            else:
                cols = ", ".join(_COLUMNAS_ANUNCIO)
                vals = ", ".join(f":{c}" for c in _COLUMNAS_ANUNCIO)
                self.con.execute(
                    f"INSERT INTO anuncios ({cols}, primera_vez, ultima_vez) VALUES ({vals}, :fecha_visto, :fecha_visto)",
                    fila)
            if solo_eval:
                self.con.execute("DELETE FROM historial_precios WHERE clave = ?", (a.clave,))
                return False
            if a.precio is None:
                return False
            ultimo = self.con.execute(
                "SELECT precio FROM historial_precios WHERE clave = ? ORDER BY fecha DESC, id DESC LIMIT 1",
                (a.clave,)).fetchone()
            if ultimo is None or abs(float(ultimo["precio"]) - float(a.precio)) >= 0.01:
                self.con.execute("INSERT INTO historial_precios (clave, precio, fecha) VALUES (?, ?, ?)",
                                 (a.clave, float(a.precio), fecha))
                return True
        return False

    def obtener_anuncio(self, clave: str) -> Anuncio | None:
        fila = self.con.execute("SELECT * FROM anuncios WHERE clave = ?", (clave,)).fetchone()
        return self._fila_a_anuncio(fila) if fila else None

    @staticmethod
    def _fila_a_anuncio(fila: sqlite3.Row) -> Anuncio:
        d = dict(fila)
        d["fotos"] = json.loads(d.get("fotos") or "[]")
        d["datos_extra"] = json.loads(d.get("datos_extra") or "{}")
        return anuncio_desde_dict(d)

    def historial_precios(self, clave: str) -> list[dict]:
        filas = self.con.execute(
            "SELECT precio, fecha FROM historial_precios WHERE clave = ? ORDER BY fecha, id", (clave,)).fetchall()
        return [dict(f) for f in filas]

    def apto_para_comparable(self, fila: dict, incluir_demo: bool = False) -> bool:
        """¿Sirve este anuncio guardado como comparable de precio?

        No sirve si: no tiene precio; su título no es limpio (salvage, rebuilt, bonded, sin título);
        fue descartado por algo que afecta el valor (inundación, motor, estafa...). Un descartado SOLO
        porque pasa del precio máximo sí sirve: es justamente el mercado; su fuente es solo_evaluacion
        (Marketcheck) o está vencido (eBay > 6 h); o es de la fuente "demo" (salvo ``incluir_demo``)."""
        if fila.get("precio") is None:
            return False
        if (fila.get("estado_titulo") or "") in TITULOS_MALOS:
            return False
        fuente = str(fila.get("fuente") or "").lower()
        if fuente == "demo" and not incluir_demo:
            return False
        if self.politica(fuente) == "solo_evaluacion":
            return False
        if self.esta_vencido(fuente, fila.get("ultima_vez") or fila.get("fecha_visto")):
            return False
        if fila.get("descartado"):
            ev = fila.get("evaluacion")
            if isinstance(ev, str):
                ev = json.loads(ev)
            motivos = (ev or {}).get("motivos_descarte") or []
            if not motivos or not all("por encima del máximo" in m for m in motivos):
                return False
        return True

    def comparables(self, marca: str | None, modelo: str | None, anio: int | None,
                    excluir_clave: str | None = None, margen_anios: int = 2,
                    incluir_demo: bool = False, millaje: int | None = None,
                    margen_millas: int | None = 40000) -> list[float]:
        """Precios guardados de carros parecidos que sirven como comparables (ver ``apto_para_comparable``):
        misma marca y modelo, año +-``margen_anios`` y, si se pasa ``millaje``, millaje +-``margen_millas``
        (config ``margen_millaje_comparables``). Los guardados sin millaje no entran cuando se filtra por
        millaje. Sin red."""
        if not marca or not modelo:
            return []
        sql = ("SELECT a.*, e.descartado, e.datos AS evaluacion FROM anuncios a "
               "LEFT JOIN evaluaciones e ON e.clave = a.clave "
               "WHERE lower(a.marca) = lower(?) AND lower(a.modelo) = lower(?) AND a.precio IS NOT NULL")
        args: list = [marca, modelo]
        if anio:
            sql += " AND a.anio BETWEEN ? AND ?"
            args += [anio - margen_anios, anio + margen_anios]
        if excluir_clave:
            sql += " AND a.clave != ?"
            args.append(excluir_clave)
        if millaje is not None and margen_millas is not None:
            sql += " AND a.millaje IS NOT NULL AND a.millaje BETWEEN ? AND ?"
            args += [int(millaje) - int(margen_millas), int(millaje) + int(margen_millas)]
        filas = [dict(f) for f in self.con.execute(sql, args).fetchall()]
        return [float(f["precio"]) for f in filas if self.apto_para_comparable(f, incluir_demo)]

    # --- evaluaciones ---
    def guardar_evaluacion(self, ev: Evaluacion) -> None:
        """Guarda (o reemplaza) la evaluación. Con política "solo_evaluacion" quita además cualquier cita
        «...» del texto del anuncio que haya quedado en motivos, señales o explicación."""
        if self.politica(ev.clave.split(":", 1)[0]) == "solo_evaluacion":
            ev = copy.deepcopy(ev)
            ev.motivos_descarte = [sin_citas(x) for x in ev.motivos_descarte]
            ev.senales_positivas = [sin_citas(x) for x in ev.senales_positivas]
            ev.senales_riesgo = [sin_citas(x) for x in ev.senales_riesgo]
            ev.checklist = [sin_citas(x) for x in ev.checklist]
            ev.explicacion = "\n".join(sin_citas(x) for x in ev.explicacion.split("\n"))
        with self.con:
            self.con.execute(
                "INSERT INTO evaluaciones (clave, fecha, descartado, puntaje, ganancia, valor_reventa, "
                "reparacion_estimada, oferta_sugerida, datos) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(clave) DO UPDATE SET fecha = excluded.fecha, descartado = excluded.descartado, "
                "puntaje = excluded.puntaje, ganancia = excluded.ganancia, valor_reventa = excluded.valor_reventa, "
                "reparacion_estimada = excluded.reparacion_estimada, oferta_sugerida = excluded.oferta_sugerida, "
                "datos = excluded.datos",
                (ev.clave, _ahora(), int(ev.descartado), int(ev.puntaje), ev.ganancia, ev.valor_reventa,
                 ev.reparacion_estimada, ev.oferta_sugerida,
                 json.dumps(ev.a_dict(), ensure_ascii=False, default=str)))

    def obtener_evaluacion(self, clave: str) -> Evaluacion | None:
        fila = self.con.execute("SELECT datos FROM evaluaciones WHERE clave = ?", (clave,)).fetchone()
        return evaluacion_desde_dict(json.loads(fila["datos"])) if fila else None

    def listar(self, orden: str = "puntaje", filtros: dict | None = None) -> list[dict]:
        """Anuncios con su evaluación (si tiene). Cada fila trae los campos del anuncio en plano y además
        ``anuncio`` (dict con los campos del Anuncio) y ``evaluacion`` (dict completo de la Evaluacion o None).
        Filtros posibles:
        puntaje_min, ganancia_min, precio_max, precio_min, distancia_max, marca, modelo, fuente,
        transmision, carroceria, texto (busca en título y descripción), incluir_descartados (True: por
        defecto vienen TODOS, el panel filtra por su cuenta), solo_evaluados (False),
        ocultar_vencidos (False), para_comparables (False: si es True, solo los que sirven como
        comparables de precio; ver ``apto_para_comparable``), incluir_demo (para comparables; False),
        limite (sin límite).

        Cada fila trae ``vencido`` (True si su fuente vence, ej. eBay > 6 h: el panel debe ocultarlo
        o pedir refrescar)."""
        f = dict(filtros or {})
        donde, args = [], []
        if not f.get("incluir_descartados", True):
            donde.append("COALESCE(e.descartado, 0) = 0")
        if f.get("solo_evaluados"):
            donde.append("e.clave IS NOT NULL")
        mapa_num = {"puntaje_min": "e.puntaje >= ?", "ganancia_min": "e.ganancia >= ?",
                    "precio_max": "a.precio <= ?", "precio_min": "a.precio >= ?",
                    "distancia_max": "a.distancia_millas <= ?"}
        for k, cond in mapa_num.items():
            if f.get(k) not in (None, ""):
                donde.append(cond)
                args.append(float(f[k]))
        for k in ("marca", "modelo", "fuente", "transmision", "carroceria"):
            if f.get(k):
                donde.append(f"lower(a.{k}) = lower(?)")
                args.append(str(f[k]))
        if f.get("texto"):
            donde.append("(a.titulo LIKE ? OR a.texto LIKE ?)")
            args += [f"%{f['texto']}%"] * 2
        orden_sql = _ORDENES.get(orden, _ORDENES["puntaje"])
        limite = int(f["limite"]) if f.get("limite") not in (None, "") else None
        sql = ("SELECT a.*, e.descartado, e.puntaje, e.ganancia, e.valor_reventa, e.reparacion_estimada, "
               "e.oferta_sugerida, e.datos AS evaluacion_json FROM anuncios a "
               "LEFT JOIN evaluaciones e ON e.clave = a.clave")
        if donde:
            sql += " WHERE " + " AND ".join(donde)
        sql += f" ORDER BY {orden_sql}"
        salida = []
        for fila in self.con.execute(sql, args).fetchall():
            d = dict(fila)
            d["fotos"] = json.loads(d.get("fotos") or "[]")
            d["datos_extra"] = json.loads(d.get("datos_extra") or "{}")
            d["es_subasta"] = bool(d.get("es_subasta"))
            if d.get("descartado") is not None:
                d["descartado"] = bool(d["descartado"])
            ej = d.pop("evaluacion_json", None)
            d["evaluacion"] = json.loads(ej) if ej else None
            # Además de los campos planos, el anuncio completo anidado (lo usa el panel: salidas/filas.py)
            d["anuncio"] = {c: d.get(c) for c in _COLUMNAS_ANUNCIO}
            d["vencido"] = self.esta_vencido(d.get("fuente"), d.get("ultima_vez"))
            if f.get("ocultar_vencidos") and d["vencido"]:
                continue
            if f.get("para_comparables") and not self.apto_para_comparable(d, bool(f.get("incluir_demo"))):
                continue
            salida.append(d)
            if limite is not None and len(salida) >= limite:
                break
        return salida

    # --- transacciones reales ---
    def registrar_transaccion(self, clave: str, tipo: str, monto: float, fecha: str | None = None,
                              notas: str = "") -> int:
        tipo = (tipo or "").strip().lower().replace("reparación", "reparacion")
        if tipo not in TIPOS_TRANSACCION:
            raise ValueError(f"tipo debe ser uno de {TIPOS_TRANSACCION}, no {tipo!r}")
        monto = float(monto)
        if monto < 0:
            raise ValueError("el monto va en positivo; el tipo dice si entra o sale plata")
        with self.con:
            cur = self.con.execute(
                "INSERT INTO transacciones (clave, tipo, monto, fecha, notas) VALUES (?, ?, ?, ?, ?)",
                (clave, tipo, monto, normalizar_fecha(fecha), notas or ""))
            return int(cur.lastrowid)

    def transacciones(self, clave: str | None = None) -> list[dict]:
        if clave:
            filas = self.con.execute("SELECT * FROM transacciones WHERE clave = ? ORDER BY fecha, id", (clave,))
        else:
            filas = self.con.execute("SELECT * FROM transacciones ORDER BY fecha, id")
        return [dict(f) for f in filas.fetchall()]

    def ventas_en_anio(self, anio: int | None = None) -> int:
        """Cuántos carros distintos se vendieron en el año calendario (1 de enero a 31 de diciembre; por
        defecto el actual). Un carro con dos registros de venta (seña + saldo) cuenta una vez. En Texas, vender 5 o más
        carros por año exige licencia de dealer (GDN); ver docs/valores_texas.toml."""
        anio = int(anio or date.today().year)
        desde, hasta = f"{anio:04d}-01-01", f"{anio:04d}-12-31"
        fila = self.con.execute(
            "SELECT COUNT(DISTINCT clave) AS n FROM transacciones WHERE tipo = 'venta' "
            "AND substr(fecha, 1, 10) BETWEEN ? AND ?", (desde, hasta)).fetchone()
        return int(fila["n"])

    def resultados(self) -> list[dict]:
        """Por carro con transacciones: ganancia real (venta - compra - reparación - otros) contra la estimada."""
        salida = []
        claves = [f["clave"] for f in self.con.execute("SELECT DISTINCT clave FROM transacciones ORDER BY clave")]
        for clave in claves:
            sumas = {t: 0.0 for t in TIPOS_TRANSACCION}
            for t in self.transacciones(clave):
                sumas[t["tipo"]] += float(t["monto"])
            vendido = sumas["venta"] > 0
            real = sumas["venta"] - sumas["compra"] - sumas["reparacion"] - sumas["otro"] if vendido else None
            ev = self.con.execute("SELECT ganancia, reparacion_estimada FROM evaluaciones WHERE clave = ?",
                                  (clave,)).fetchone()
            salida.append({
                "clave": clave, **sumas, "vendido": vendido, "ganancia_real": real,
                "ganancia_estimada": ev["ganancia"] if ev else None,
                "reparacion_estimada": ev["reparacion_estimada"] if ev else None,
                "diferencia": (real - ev["ganancia"]) if (vendido and ev and ev["ganancia"] is not None) else None,
            })
        return salida
