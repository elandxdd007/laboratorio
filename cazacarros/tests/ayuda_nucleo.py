"""Ayudas compartidas por las pruebas del núcleo (Cris 2). Sin red."""

import json
from pathlib import Path

from cazacarros.config import RAIZ, cargar_config
from cazacarros.modelos import Anuncio, anuncio_desde_dict

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def config_prueba(**cambios) -> dict:
    """Config del ejemplo (no la config.toml local, para que las pruebas no dependan de la PC)."""
    cfg = cargar_config(str(RAIZ / "config.ejemplo.toml"))
    cfg.update(cambios)
    return cfg


def anuncio(texto: str = "", titulo: str = "2008 Honda Civic LX", **kw) -> Anuncio:
    datos = dict(fuente="prueba", id_fuente=kw.pop("id_fuente", "x1"), url=None, titulo=titulo, texto=texto,
                 precio=1800.0, anio=None, marca=None, modelo=None, version=None, millaje=150000,
                 transmision=None, carroceria=None, vin=None, zip="77001", distancia_millas=15.0,
                 dias_publicado=3, fotos=["1.jpg", "2.jpg", "3.jpg", "4.jpg", "5.jpg"])
    datos.update(kw)
    return Anuncio(**datos)


def fixtures() -> dict[str, Anuncio]:
    with open(FIXTURES / "anuncios_ejemplo.json", encoding="utf-8") as fh:
        datos = json.load(fh)
    return {d["id_fuente"]: anuncio_desde_dict(d) for d in datos["anuncios"]}


# Precios comparables inventados por modelo (para no salir a internet).
COMPARABLES = {
    "Civic": [4200, 3900, 4500, 3800, 4100, 4300, 3950],
    "Corolla": [4600, 4400, 4900, 4300, 4700],
    "Altima": [3600, 3400, 3900, 3500],
    "Ranger": [5200, 4800, 5500],
    "Accord": [8900, 9500, 9200, 8700],
    "Mazda3": [5200, 5600, 4900],
    "Cobalt": [2900, 3100, 2700, 3000],
    "Elantra": [2600, 2900, 2500],
    "Focus": [2800, 3000, 2600, 3100],
    "Sentra": [3600, 3800, 3400, 3900],
}
