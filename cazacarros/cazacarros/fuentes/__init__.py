"""Conectores de cazacarros (Cris 3): de dónde salen los anuncios.

- marketcheck.Marketcheck y ebay.Ebay implementan la interfaz Fuente del CONTRATO (disponible / buscar).
- manual.desde_texto: modo manual para Craigslist, OfferUp y Facebook (no se automatizan).
- nhtsa: VIN, recalls y quejas. comparables: precios de anuncios parecidos.
"""
from __future__ import annotations

from typing import Protocol

from .ebay import Ebay
from .marketcheck import Marketcheck


class Fuente(Protocol):
    nombre: str

    def disponible(self, secretos: dict) -> tuple[bool, str]: ...

    def buscar(self, config: dict, secretos: dict) -> list: ...


def todas() -> list[Fuente]:
    """Las fuentes automáticas (con API oficial). El modo manual no está aquí: no busca, recibe texto."""
    return [Marketcheck(), Ebay()]


def estado(secretos: dict) -> list[tuple[str, bool, str]]:
    """[(nombre, disponible, motivo)] para mostrar en `python -m cazacarros fuentes`."""
    return [(f.nombre, *f.disponible(secretos)) for f in todas()]


__all__ = ["Fuente", "todas", "estado", "Marketcheck", "Ebay"]