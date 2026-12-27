"""Modelos de datos compartidos (ver CONTRATO.md, sección 1)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields


@dataclass
class Anuncio:
    fuente: str                 # "marketcheck", "ebay", "manual", ...
    id_fuente: str              # id dentro de la fuente (manual: hash del texto/url)
    url: str | None
    titulo: str                 # título del anuncio tal cual
    texto: str                  # descripción completa tal cual
    precio: float | None
    anio: int | None
    marca: str | None           # normalizada: "Honda", "Toyota", ...
    modelo: str | None          # normalizado: "Civic"
    version: str | None         # "EX", "LX"...
    millaje: int | None
    transmision: str | None     # "manual" | "automatica" | None
    carroceria: str | None      # "sedan" | "cupe" | "hatchback" | "pickup" | "suv" | "van" | "otro" | None
    vin: str | None
    zip: str | None
    distancia_millas: float | None
    dias_publicado: int | None
    fotos: list[str] = field(default_factory=list)
    vendedor: str | None = None          # "particular" | "dealer" | None
    estado_titulo: str | None = None     # "limpio" | "salvage" | "rebuilt" | "bonded" | "sin_titulo" | None
    es_subasta: bool = False
    fecha_visto: str = ""                # ISO 8601
    datos_extra: dict = field(default_factory=dict)  # lo que devolvió la fuente, por si sirve

    @property
    def clave(self) -> str:
        return f"{self.fuente}:{self.id_fuente}"

    def a_dict(self) -> dict:
        return asdict(self)


@dataclass
class Evaluacion:
    clave: str
    descartado: bool
    motivos_descarte: list[str]
    senales_positivas: list[str]
    senales_riesgo: list[str]
    fallas_detectadas: list[str]         # claves de la tabla de fallas
    reparacion_estimada: float
    valor_reventa: float | None
    n_comparables: int
    costos: dict[str, float]             # {"impuesto": .., "titulo_registro": .., "tarifas_subasta": ..}
    ganancia: float | None
    puntaje: int                         # 0..100
    desglose_puntaje: dict[str, float]
    oferta_sugerida: float | None
    explicacion: str                     # 3 o 4 líneas en español
    checklist: list[str]                 # qué revisar en persona
    recalls: list[dict] = field(default_factory=list)
    vin_decodificado: dict = field(default_factory=dict)

    def a_dict(self) -> dict:
        return asdict(self)


_CAMPOS_ANUNCIO = {f.name for f in fields(Anuncio)}
_CAMPOS_EVALUACION = {f.name for f in fields(Evaluacion)}


def anuncio_desde_dict(d: dict) -> Anuncio:
    """Crea un Anuncio desde un dict (JSON, fila de la base). Ignora claves desconocidas;
    los campos obligatorios que falten quedan en None (o "" para los de texto)."""
    datos = {k: v for k, v in d.items() if k in _CAMPOS_ANUNCIO}
    for obligatorio in ("fuente", "id_fuente", "titulo", "texto"):
        datos.setdefault(obligatorio, "")
    for opcional in ("url", "precio", "anio", "marca", "modelo", "version", "millaje",
                     "transmision", "carroceria", "vin", "zip", "distancia_millas",
                     "dias_publicado"):
        datos.setdefault(opcional, None)
    if datos.get("fotos") is None:
        datos["fotos"] = []
    if datos.get("datos_extra") is None:
        datos["datos_extra"] = {}
    datos["es_subasta"] = bool(datos.get("es_subasta", False))
    if datos.get("fecha_visto") is None:
        datos["fecha_visto"] = ""
    return Anuncio(**datos)


def evaluacion_desde_dict(d: dict) -> Evaluacion:
    """Crea una Evaluacion desde un dict (lo inverso de ``Evaluacion.a_dict``)."""
    datos = {k: v for k, v in d.items() if k in _CAMPOS_EVALUACION}
    return Evaluacion(**datos)
