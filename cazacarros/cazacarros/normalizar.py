"""Normalización de anuncios: marca, modelo, año, millaje, transmisión, carrocería y título.

Solo completa lo que falta (o lo que vino en un formato raro); nunca pisa un dato explícito
de la fuente salvo para ponerlo en la forma canónica ("chevy" -> "Chevrolet", "Automatic" -> "automatica").
"""

from __future__ import annotations

import copy
import re
from datetime import datetime, timezone

from .modelos import Anuncio
from .textos import buscar, limpiar

MARCAS = {
    "honda": "Honda", "toyota": "Toyota", "nissan": "Nissan", "mazda": "Mazda", "ford": "Ford",
    "chevrolet": "Chevrolet", "chevy": "Chevrolet", "hyundai": "Hyundai", "kia": "Kia",
    "volkswagen": "Volkswagen", "vw": "Volkswagen", "subaru": "Subaru", "mitsubishi": "Mitsubishi",
    "dodge": "Dodge", "chrysler": "Chrysler", "buick": "Buick", "pontiac": "Pontiac",
    "saturn": "Saturn", "mercury": "Mercury", "lexus": "Lexus", "acura": "Acura",
    "infiniti": "Infiniti", "bmw": "BMW", "mercedes-benz": "Mercedes-Benz", "mercedes": "Mercedes-Benz",
    "benz": "Mercedes-Benz", "audi": "Audi", "volvo": "Volvo", "mini": "Mini", "scion": "Scion",
    "suzuki": "Suzuki", "jeep": "Jeep", "ram": "Ram", "gmc": "GMC", "cadillac": "Cadillac",
    "lincoln": "Lincoln", "fiat": "Fiat", "oldsmobile": "Oldsmobile", "plymouth": "Plymouth",
}

# (patrón sobre texto limpio, marca, modelo, carrocería por defecto)
_MODELOS: list[tuple[str, str, str, str]] = [
    # Sedanes / hatch / cupés comunes
    (r"civic", "Honda", "Civic", "sedan"), (r"accord", "Honda", "Accord", "sedan"),
    (r"\bfit\b", "Honda", "Fit", "hatchback"), (r"insight", "Honda", "Insight", "hatchback"),
    (r"corolla", "Toyota", "Corolla", "sedan"), (r"camry", "Toyota", "Camry", "sedan"),
    (r"yaris", "Toyota", "Yaris", "hatchback"), (r"prius", "Toyota", "Prius", "hatchback"),
    (r"\bmatrix\b", "Toyota", "Matrix", "hatchback"), (r"avalon", "Toyota", "Avalon", "sedan"),
    (r"\becho\b", "Toyota", "Echo", "sedan"), (r"celica", "Toyota", "Celica", "cupe"),
    (r"sentra", "Nissan", "Sentra", "sedan"), (r"altima", "Nissan", "Altima", "sedan"),
    (r"versa", "Nissan", "Versa", "sedan"), (r"maxima", "Nissan", "Maxima", "sedan"),
    (r"\bcube\b", "Nissan", "Cube", "hatchback"),
    (r"mazda ?3|\bmazda3\b", "Mazda", "Mazda3", "sedan"), (r"mazda ?6", "Mazda", "Mazda6", "sedan"),
    (r"protege", "Mazda", "Protege", "sedan"), (r"miata|mx-?5", "Mazda", "MX-5 Miata", "cupe"),
    (r"focus", "Ford", "Focus", "sedan"), (r"fusion", "Ford", "Fusion", "sedan"),
    (r"fiesta", "Ford", "Fiesta", "hatchback"), (r"taurus", "Ford", "Taurus", "sedan"),
    (r"mustang", "Ford", "Mustang", "cupe"), (r"crown vic", "Ford", "Crown Victoria", "sedan"),
    (r"grand marquis", "Mercury", "Grand Marquis", "sedan"),
    (r"elantra", "Hyundai", "Elantra", "sedan"), (r"sonata", "Hyundai", "Sonata", "sedan"),
    (r"accent", "Hyundai", "Accent", "sedan"), (r"veloster", "Hyundai", "Veloster", "hatchback"),
    (r"cruze", "Chevrolet", "Cruze", "sedan"), (r"malibu", "Chevrolet", "Malibu", "sedan"),
    (r"impala", "Chevrolet", "Impala", "sedan"), (r"cobalt", "Chevrolet", "Cobalt", "sedan"),
    (r"\bsonic\b", "Chevrolet", "Sonic", "sedan"), (r"\baveo\b", "Chevrolet", "Aveo", "sedan"),
    (r"cavalier", "Chevrolet", "Cavalier", "sedan"), (r"\bspark\b", "Chevrolet", "Spark", "hatchback"),
    (r"camaro", "Chevrolet", "Camaro", "cupe"),
    (r"optima", "Kia", "Optima", "sedan"), (r"\bforte\b", "Kia", "Forte", "sedan"),
    (r"\brio\b", "Kia", "Rio", "sedan"), (r"\bsoul\b", "Kia", "Soul", "hatchback"),
    (r"jetta", "Volkswagen", "Jetta", "sedan"), (r"passat", "Volkswagen", "Passat", "sedan"),
    (r"\bgolf\b|\bgti\b", "Volkswagen", "Golf", "hatchback"), (r"beetle", "Volkswagen", "Beetle", "cupe"),
    (r"impreza", "Subaru", "Impreza", "sedan"), (r"legacy", "Subaru", "Legacy", "sedan"),
    (r"lancer", "Mitsubishi", "Lancer", "sedan"), (r"galant", "Mitsubishi", "Galant", "sedan"),
    (r"mirage", "Mitsubishi", "Mirage", "hatchback"),
    (r"\bxb\b", "Scion", "xB", "hatchback"), (r"\btc\b", "Scion", "tC", "cupe"),
    (r"\bxd\b", "Scion", "xD", "hatchback"),
    (r"\bg6\b", "Pontiac", "G6", "sedan"), (r"grand prix", "Pontiac", "Grand Prix", "sedan"),
    (r"\bion\b", "Saturn", "Ion", "sedan"), (r"lacrosse", "Buick", "LaCrosse", "sedan"),
    (r"lesabre", "Buick", "LeSabre", "sedan"), (r"\bdart\b", "Dodge", "Dart", "sedan"),
    (r"avenger", "Dodge", "Avenger", "sedan"), (r"\bneon\b", "Dodge", "Neon", "sedan"),
    (r"charger", "Dodge", "Charger", "sedan"), (r"\b200\b(?=.*chrysler)|chrysler 200", "Chrysler", "200", "sedan"),
    (r"\bes ?3[05]0\b", "Lexus", "ES", "sedan"), (r"\btsx\b", "Acura", "TSX", "sedan"),
    (r"\btl\b", "Acura", "TL", "sedan"), (r"\bg35\b|\bg37\b", "Infiniti", "G", "sedan"),
    (r"3[- ]series|\b3[2-3][0-9]i\b", "BMW", "3 Series", "sedan"),
    # Pickups
    (r"f-?150|f-?250|f-?350", "Ford", "F-150", "pickup"), (r"ranger", "Ford", "Ranger", "pickup"),
    (r"silverado", "Chevrolet", "Silverado", "pickup"), (r"colorado", "Chevrolet", "Colorado", "pickup"),
    (r"\bs-?10\b", "Chevrolet", "S-10", "pickup"), (r"\bsierra\b", "GMC", "Sierra", "pickup"),
    (r"tacoma", "Toyota", "Tacoma", "pickup"), (r"tundra", "Toyota", "Tundra", "pickup"),
    (r"frontier", "Nissan", "Frontier", "pickup"), (r"titan", "Nissan", "Titan", "pickup"),
    (r"ram ?1500|ram ?2500|dodge ram", "Ram", "1500", "pickup"), (r"dakota", "Dodge", "Dakota", "pickup"),
    (r"ridgeline", "Honda", "Ridgeline", "pickup"),
    # SUV
    (r"cr-?v", "Honda", "CR-V", "suv"), (r"pilot", "Honda", "Pilot", "suv"),
    (r"rav ?4", "Toyota", "RAV4", "suv"), (r"highlander", "Toyota", "Highlander", "suv"),
    (r"4runner", "Toyota", "4Runner", "suv"), (r"explorer", "Ford", "Explorer", "suv"),
    (r"escape", "Ford", "Escape", "suv"), (r"expedition", "Ford", "Expedition", "suv"),
    (r"\bedge\b", "Ford", "Edge", "suv"), (r"tahoe", "Chevrolet", "Tahoe", "suv"),
    (r"suburban", "Chevrolet", "Suburban", "suv"), (r"equinox", "Chevrolet", "Equinox", "suv"),
    (r"trailblazer", "Chevrolet", "Trailblazer", "suv"), (r"rogue", "Nissan", "Rogue", "suv"),
    (r"pathfinder", "Nissan", "Pathfinder", "suv"), (r"murano", "Nissan", "Murano", "suv"),
    (r"wrangler", "Jeep", "Wrangler", "suv"), (r"cherokee", "Jeep", "Cherokee", "suv"),
    (r"liberty", "Jeep", "Liberty", "suv"), (r"durango", "Dodge", "Durango", "suv"),
    (r"tucson", "Hyundai", "Tucson", "suv"), (r"santa fe", "Hyundai", "Santa Fe", "suv"),
    (r"sorento", "Kia", "Sorento", "suv"), (r"sportage", "Kia", "Sportage", "suv"),
    (r"forester", "Subaru", "Forester", "suv"), (r"outback", "Subaru", "Outback", "suv"),
    (r"cx-?5|cx-?9", "Mazda", "CX-5", "suv"), (r"yukon", "GMC", "Yukon", "suv"),
    (r"envoy", "GMC", "Envoy", "suv"), (r"tahoe", "Chevrolet", "Tahoe", "suv"),
    # Vans
    (r"odyssey", "Honda", "Odyssey", "van"), (r"sienna", "Toyota", "Sienna", "van"),
    (r"grand caravan|\bcaravan\b", "Dodge", "Grand Caravan", "van"),
    (r"town (and|&) country", "Chrysler", "Town & Country", "van"), (r"pacifica", "Chrysler", "Pacifica", "van"),
    (r"\bquest\b", "Nissan", "Quest", "van"), (r"sedona", "Kia", "Sedona", "van"),
    (r"transit", "Ford", "Transit", "van"), (r"econoline|e-?150|e-?250", "Ford", "Econoline", "van"),
    (r"express (van|1500|2500)|chevy express", "Chevrolet", "Express", "van"),
]
_MODELOS_RX = [(re.compile(p), ma, mo, ca) for p, ma, mo, ca in _MODELOS]

_CARROCERIAS_TEXTO = [
    (r"\bhatch(back)?\b|\b[35] ?door\b|\b[35]dr\b", "hatchback"),
    (r"\bcoupe\b|\bcupe\b|\b2 ?door\b|\b2dr\b|\bdos puertas\b", "cupe"),
    (r"\bsedan\b|\b4 ?door\b|\b4dr\b|\bcuatro puertas\b", "sedan"),
    (r"\bpick ?up\b|\btruck\b|\bcamioneta de carga\b|\btroca\b|\bcrew cab\b|\bextended cab\b", "pickup"),
    (r"\bsuv\b|\bcrossover\b", "suv"),
    (r"\bminivan\b|\bvan\b", "van"),
    (r"\bwagon\b|\bconvertible\b", "otro"),
]
_SINONIMOS_CARROCERIA = {
    "sedan": "sedan", "saloon": "sedan", "coupe": "cupe", "cupe": "cupe", "hatchback": "hatchback",
    "hatch": "hatchback", "pickup": "pickup", "pick-up": "pickup", "truck": "pickup",
    "suv": "suv", "sport utility": "suv", "crossover": "suv", "van": "van", "minivan": "van",
    "wagon": "otro", "convertible": "otro",
}

# Transmisión
_RX_MANUAL = (
    r"\bmanual (transmission|trans|tranny|gearbox|5|6|five|six)\b|\bstick ?shift\b|\bstick\b(?! on| up)|"
    r"\b[56][ -]?(speed|spd|sp)\b(?! auto)|\b(five|six)[ -]speed\b(?! auto)|"
    r"\bstandard (transmission|trans|shift)\b|\btransmission:? ?manual\b|\btrans:? ?manual\b|"
    r"\bmanual\b(?!\s*(windows?|locks?|seats?|mirrors?|a/?c|ac|climate|included|book|owners))|"
    r"\btransmision (manual|estandar)\b|(?<!equipo )\bestandar\b(?! de)|\bde palanca\b|\bcaja (manual|estandar)\b"
)
_RX_AUTO = (
    r"\bautomatic\b(?!\s*(headlights?|climate|wipers?|lights?|locks?|windows?|temperature|start))|"
    r"\bauto (trans|transmission)\b|\btransmission:? ?auto|\btrans:? ?auto|\b[0-9][ -]?speed auto|"
    r"\bcvt\b|\bautomatic?o\b|\bautomatica\b|\btransmision automatica\b|\bat\b(?= trans)"
)
_RX_MANUAL_C = re.compile(_RX_MANUAL)
_RX_AUTO_C = re.compile(_RX_AUTO)
_RX_OWNERS = re.compile(r"(owners?|service|repair|user|shop)\s*$")

# Título
_RX_TITULO = {
    "rebuilt": r"\b(rebuilt|reconstructed|rebuild|restored) (title|status)\b|\btitle (is |status )?(rebuilt|reconstructed)\b|"
               r"\btitulo (reconstruido|rebuilt)\b|\brebuilt/salvage\b",
    "salvage": r"\bsalvage(d)?\b(?! yard| yards| parts)|\bsalvamento\b|\btitulo (de )?salvage\b",
    "bonded": r"\bbonded (title|titulo)\b|\btitle (is )?bonded\b|\btitulo bonded\b|\bbond title\b",
    "sin_titulo": r"\bno title\b(?! (issues?|problems?))|\bwithout (a |the )?title\b|\blost (the )?title\b|"
                  r"\btitle (is |was )?lost\b|\bmissing title\b|\bsin titulo\b|\bno tengo (el )?titulo\b|"
                  r"\bbill of sale only\b|\bsolo (con )?(factura|bill of sale)\b|\bno papers\b|\bsin papeles\b",
    "limpio": r"\bclean (tx |texas )?title\b|\bblue title\b|\btitle (is )?clean\b|\btitulo (limpio|azul)\b|"
              r"\bclean blue title\b|\btitulo en mano\b|\btitle in hand\b",
}
_RX_TITULO_C = {k: re.compile(v) for k, v in _RX_TITULO.items()}
_PRIORIDAD_TITULO = ("sin_titulo", "salvage", "rebuilt", "bonded", "limpio")

_RX_ANIO = re.compile(r"\b(19[89][0-9]|20[0-3][0-9])\b")
_RX_MILLAS = [
    re.compile(r"\b(\d{2,3})(?:[.,](\d))? ?k\b ?(miles|mi|millas|mileage)?"),
    re.compile(r"\b(\d{1,3}(?:,\d{3})+|\d{4,6}) ?(miles|mi\b|millas|original miles)"),
    re.compile(r"\b(mileage|millaje|millas|odometer|odo|miles):? ?(\d{1,3}(?:,\d{3})+|\d{4,6}|\d{2,3} ?k)\b"),
]
_RX_VIN = re.compile(r"\b([A-HJ-NPR-Z0-9]{17})\b")


def nombre_carro(marca: str | None, modelo: str | None) -> str:
    """ "Mazda" + "Mazda3" -> "Mazda3" (sin repetir la marca); "Honda" + "Civic" -> "Honda Civic"."""
    marca, modelo = (marca or "").strip(), (modelo or "").strip()
    if marca and modelo and limpiar(modelo).replace(" ", "").startswith(limpiar(marca).replace(" ", "")):
        return modelo
    return " ".join(p for p in (marca, modelo) if p)


def detectar_estado_titulo(texto_limpio: str) -> str | None:
    """El peor estado mencionado (no negado) gana: sin_titulo > salvage > rebuilt > bonded > limpio."""
    hallados = set()
    for estado, rx in _RX_TITULO_C.items():
        negable = estado != "sin_titulo"
        if buscar(texto_limpio, rx, negable=negable):
            hallados.add(estado)
    for estado in _PRIORIDAD_TITULO:
        if estado in hallados:
            return estado
    return None


def detectar_transmision(titulo_limpio: str, texto_limpio: str) -> str | None:
    def tiene(rx, t):
        for m in rx.finditer(t):
            if _RX_OWNERS.search(t[:m.start()]):
                continue    # "owners manual"
            return True
        return False

    for t in (titulo_limpio, texto_limpio):
        man, aut = tiene(_RX_MANUAL_C, t), tiene(_RX_AUTO_C, t)
        if man and not aut:
            return "manual"
        if aut and not man:
            return "automatica"
    return None


def normalizar_transmision(valor: str | None) -> str | None:
    if not valor:
        return None
    v = limpiar(valor)
    if any(x in v for x in ("manual", "stick", "standard", "estandar")) or v in ("mt", "m"):
        return "manual"
    if any(x in v for x in ("auto", "cvt")) or v in ("at", "a"):
        return "automatica"
    return None


def normalizar_carroceria(valor: str | None) -> str | None:
    if not valor:
        return None
    v = limpiar(valor).strip()
    if v in _SINONIMOS_CARROCERIA:
        return _SINONIMOS_CARROCERIA[v]
    for clave, canon in _SINONIMOS_CARROCERIA.items():
        if clave in v:
            return canon
    if "sport utility" in v or "multipurpose" in v:
        return "suv"
    return "otro"


def detectar_modelo(texto_limpio: str) -> tuple[str, str, str] | None:
    """(marca, modelo, carrocería por defecto) del primer modelo conocido que aparezca."""
    mejor = None
    for rx, marca, modelo, carroceria in _MODELOS_RX:
        m = rx.search(texto_limpio)
        if m and (mejor is None or m.start() < mejor[0]):
            mejor = (m.start(), marca, modelo, carroceria)
    return mejor[1:] if mejor else None


def detectar_marca(texto_limpio: str) -> str | None:
    mejor = None
    for clave, canon in MARCAS.items():
        m = re.search(rf"\b{re.escape(clave)}\b", texto_limpio)
        if m and (mejor is None or m.start() < mejor[0]):
            mejor = (m.start(), canon)
    return mejor[1] if mejor else None


def detectar_millaje(texto_limpio: str) -> int | None:
    for rx in _RX_MILLAS:
        m = rx.search(texto_limpio)
        if not m:
            continue
        grupos = [g for g in m.groups() if g]
        if rx is _RX_MILLAS[0]:
            miles = int(m.group(1)) * 1000 + (int(m.group(2)) * 100 if m.group(2) else 0)
            if m.group(3) or 20 <= int(m.group(1)) <= 400:
                return miles
            continue
        crudo = grupos[1] if rx is _RX_MILLAS[2] else grupos[0]
        crudo = crudo.replace(",", "").replace(" ", "")
        if crudo.endswith("k"):
            return int(crudo[:-1]) * 1000
        valor = int(crudo)
        if 1000 <= valor <= 500000:
            return valor
    return None


def normalizar(a: Anuncio) -> Anuncio:
    """Devuelve una COPIA normalizada del anuncio (no modifica el original)."""
    n = copy.deepcopy(a)
    titulo = limpiar(n.titulo)
    texto = limpiar(n.texto)
    todo = f"{titulo}\n{texto}"

    if n.marca:
        n.marca = MARCAS.get(limpiar(n.marca).strip(), n.marca.strip().title())
    modelo_det = detectar_modelo(titulo) or detectar_modelo(texto)
    if not n.marca:
        n.marca = detectar_marca(titulo) or (modelo_det[0] if modelo_det else None) or detectar_marca(texto)
    if n.modelo:
        n.modelo = n.modelo.strip()
        det = detectar_modelo(limpiar(n.modelo))
        if det and (not n.marca or det[0] == n.marca):
            n.modelo = det[1]
    elif modelo_det and (not n.marca or modelo_det[0] == n.marca):
        n.modelo = modelo_det[1]

    if not n.anio:
        m = _RX_ANIO.search(titulo) or _RX_ANIO.search(texto)
        if m:
            n.anio = int(m.group(1))
    if n.millaje is None:
        n.millaje = detectar_millaje(titulo) or detectar_millaje(texto)
    if n.precio is not None:
        n.precio = float(n.precio)

    n.transmision = normalizar_transmision(n.transmision) or detectar_transmision(titulo, texto)

    carroceria = normalizar_carroceria(n.carroceria) if n.carroceria else None
    if not carroceria and modelo_det and modelo_det[2] in ("pickup", "suv", "van"):
        carroceria = modelo_det[2]     # "F-150 4 door" sigue siendo pickup
    if not carroceria:
        for patron, canon in _CARROCERIAS_TEXTO:
            if re.search(patron, titulo):
                carroceria = canon
                break
    if not carroceria and modelo_det:
        carroceria = modelo_det[2]
        # Un Civic/Accord/Corolla puede ser cupé o hatch: lo dice el texto.
        if carroceria in ("sedan", "cupe", "hatchback"):
            for patron, canon in _CARROCERIAS_TEXTO[:3]:
                if re.search(patron, texto):
                    carroceria = canon
                    break
    if not carroceria:
        # En la descripción solo se buscan carrocerías de auto: "vendo porque compré una truck"
        # no convierte un sedán desconocido en pickup.
        for patron, canon in _CARROCERIAS_TEXTO:
            if canon in ("pickup", "suv", "van"):
                continue
            if re.search(patron, texto):
                carroceria = canon
                break
    n.carroceria = carroceria

    estado_texto = detectar_estado_titulo(todo)
    if n.estado_titulo:
        n.estado_titulo = limpiar(n.estado_titulo).strip().replace(" ", "_")
        if n.estado_titulo in ("clean", "blue"):
            n.estado_titulo = "limpio"
        # el texto puede contradecir a la fuente: queda el peor
        if estado_texto and _PRIORIDAD_TITULO.index(estado_texto) < _PRIORIDAD_TITULO.index(
                n.estado_titulo if n.estado_titulo in _PRIORIDAD_TITULO else "limpio"):
            n.estado_titulo = estado_texto
    else:
        n.estado_titulo = estado_texto

    if n.vin:
        n.vin = n.vin.strip().upper()
    else:
        m = _RX_VIN.search(f"{n.titulo}\n{n.texto}".upper())
        if m and re.search(r"[0-9]", m.group(1)) and re.search(r"[A-Z]", m.group(1)):
            n.vin = m.group(1)
    if n.vendedor:
        v = limpiar(n.vendedor)
        n.vendedor = "dealer" if "dealer" in v else ("particular" if v else None)
    if n.zip is not None:
        n.zip = str(n.zip).strip()[:5]
    if not n.fecha_visto:
        n.fecha_visto = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    return n
