"""Utilidades de texto para reglas y fallas: normalización y búsqueda con negaciones.

La idea es evitar falsos positivos tontos:
- "no flood", "never been in a flood", "flood free", "sin inundación"  -> negado, no cuenta.
- "no rust or dents"                                                     -> "dents" también negado.
- "runs good no problems, salvage title"                                 -> "salvage" SÍ cuenta.
- "new battery", "alternator was replaced"                               -> ya arreglado, no es falla.
"""

from __future__ import annotations

import re
import unicodedata

# Palabras que niegan lo que viene después (texto ya sin tildes ni apóstrofes).
NEGADORES = {
    "no", "not", "never", "without", "non", "zero", "nor", "nope", "none",
    "isnt", "wasnt", "hasnt", "havent", "hadnt", "doesnt", "didnt", "aint", "arent", "werent",
    "sin", "nunca", "ni", "nada", "cero", "ningun", "ninguna", "jamas",
}
# Palabras de relleno que pueden ir entre el negador y lo negado ("never BEEN IN A flood").
RELLENO = {
    "been", "in", "a", "an", "any", "ever", "has", "had", "have", "was", "were", "is", "are",
    "the", "its", "it", "this", "car", "vehicle", "of", "signs", "sign", "evidence", "history",
    "known", "previous", "prior", "major", "real", "damage", "title",
    "ha", "sido", "tiene", "tenido", "es", "fue", "de", "del", "por", "el", "la", "los", "las",
    "un", "una", "le", "lo", "hay", "senales", "historial",
}
CONJUNCIONES = {"or", "and", "nor", "y", "o", "ni", "&", "/"}
# Indicadores de que la falla ya fue arreglada.
REPARADO_ANTES = {
    "new", "brand", "replaced", "fixed", "rebuilt", "reman", "remanufactured", "upgraded",
    "nuevo", "nueva", "nuevos", "nuevas", "cambiado", "cambiada", "cambie", "reemplazado",
    "reemplazada", "recien", "arreglado", "arreglada",
}
_REPARADO_DESPUES = re.compile(
    r"^\s*(?:(?:was|were|has|have|been|just|recently|got|are|is|all|fue|fueron|ya|se|le|recien|\(|-)\s*)*"
    r"(?:replaced|changed|fixed|done|installed|new|redone|rebuilt|cambiad[oa]s?|reemplazad[oa]s?|"
    r"arreglad[oa]s?|nuev[oa]s?|cambie|cambio)\b"
)
_NEGADO_DESPUES = re.compile(r"^\s*(?:-\s*)?free\b|^\s*:\s*(?:no|none|nope|ninguno|ninguna)\b")
_CORTE_CLAUSULA = re.compile(r"[.;!?\n,|]")
_PALABRA = re.compile(r"[a-z0-9&/]+")


def limpiar(texto: str | None) -> str:
    """Minúsculas, sin tildes, sin apóstrofes y con espacios simples ("doesn’t" -> "doesnt")."""
    if not texto:
        return ""
    t = unicodedata.normalize("NFKD", str(texto))
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = t.lower().replace("’", "").replace("'", "").replace("`", "").replace("´", "")
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    return t


def _palabras_previas(texto: str, inicio: int) -> list[str]:
    """Palabras de la misma cláusula antes de ``inicio`` (la más cercana al final)."""
    previo = texto[:inicio]
    cortes = list(_CORTE_CLAUSULA.finditer(previo))
    if cortes:
        previo = previo[cortes[-1].end():]
    return _PALABRA.findall(previo)


def esta_negado(texto: str, inicio: int, fin: int) -> bool:
    """¿La coincidencia texto[inicio:fin] está negada? (texto ya pasado por ``limpiar``)."""
    if _NEGADO_DESPUES.match(texto[fin:]):
        return True
    palabras = _palabras_previas(texto, inicio)
    i = len(palabras) - 1
    pasos = 0
    while i >= 0 and pasos < 7:
        p = palabras[i]
        if p in NEGADORES:
            return True
        if p in RELLENO:
            i -= 1
        elif p in CONJUNCIONES:
            i -= 2          # salta la conjunción y el sustantivo anterior: "no rust OR dents"
        else:
            return False
        pasos += 1
    return False


def ya_reparado(texto: str, inicio: int, fin: int) -> bool:
    """¿La coincidencia habla de algo ya arreglado? ("new battery", "pump was replaced")."""
    previas = _palabras_previas(texto, inicio)[-3:]
    if any(p in REPARADO_ANTES for p in previas):
        return True
    return bool(_REPARADO_DESPUES.match(texto[fin:]))


def buscar(texto_limpio: str, patron: str | re.Pattern, *, negable: bool = True,
           saltar_reparado: bool = False) -> list[re.Match]:
    """Coincidencias de ``patron`` que cuentan (no negadas y, si se pide, no ya reparadas)."""
    rx = patron if isinstance(patron, re.Pattern) else re.compile(patron)
    salida = []
    for m in rx.finditer(texto_limpio):
        if negable and esta_negado(texto_limpio, m.start(), m.end()):
            continue
        if saltar_reparado and ya_reparado(texto_limpio, m.start(), m.end()):
            continue
        salida.append(m)
    return salida


def menciona(texto_limpio: str, patron: str | re.Pattern, **kw) -> bool:
    return bool(buscar(texto_limpio, patron, **kw))


def fragmento(texto_limpio: str, m: re.Match, ancho: int = 25) -> str:
    """Pedacito de texto alrededor de la coincidencia, para explicar por qué se marcó."""
    a = max(0, m.start() - ancho)
    b = min(len(texto_limpio), m.end() + ancho)
    trozo = re.sub(r"\s*\n\s*", " / ", texto_limpio[a:b].strip())
    return ("…" if a > 0 else "") + trozo + ("…" if b < len(texto_limpio) else "")


_RX_CITA_PAREN = re.compile(r"\s*\(«[^»]*»\)")
_RX_CITA = re.compile(r":?\s*«[^»]*»")


def sin_citas(s: str) -> str:
    """Quita las citas «...» del texto del anuncio, dejando la descripción genérica.
    "Inundación o mención de agua: «flood car»" -> "Inundación o mención de agua".
    Se usa con fuentes cuyos términos no permiten guardar su contenido (Marketcheck)."""
    return _RX_CITA.sub("", _RX_CITA_PAREN.sub("", s)).strip()
