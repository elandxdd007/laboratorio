"""Crea objetos Anuncio (definido por Cris 2 en cazacarros/modelos.py) sin acoplarse de más.

La importación es perezosa: así `cazacarros.fuentes` se puede importar aunque modelos.py todavía no exista,
y los campos que el modelo no tenga se guardan en datos_extra en vez de romper.
"""
from __future__ import annotations

import dataclasses
from datetime import datetime, timezone


def clase_anuncio():
    from cazacarros.modelos import Anuncio  # noqa: WPS433 (import perezoso a propósito)
    return Anuncio


def ahora_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def nuevo_anuncio(**campos):
    Anuncio = clase_anuncio()
    nombres = {f.name for f in dataclasses.fields(Anuncio)} if dataclasses.is_dataclass(Anuncio) else None
    campos.setdefault("fecha_visto", ahora_iso())
    campos.setdefault("fotos", [])
    campos.setdefault("datos_extra", {})
    if nombres is not None:
        sobrantes = {k: v for k, v in campos.items() if k not in nombres}
        campos = {k: v for k, v in campos.items() if k in nombres}
        if sobrantes and "datos_extra" in nombres:
            campos["datos_extra"] = {**campos.get("datos_extra", {}), **sobrantes}
    return Anuncio(**campos)
