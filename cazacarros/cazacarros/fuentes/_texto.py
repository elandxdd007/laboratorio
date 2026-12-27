"""Vocabulario y extractores de texto compartidos por los conectores (marcas, modelos, precio, millaje...).

Todo funciona con texto en inglés y en español, tal como lo pega el usuario desde Craigslist, OfferUp o Facebook.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime

# ---------------------------------------------------------------------------
# Marcas y modelos comunes. modelo -> carrocería típica (el texto puede corregirla).
# ---------------------------------------------------------------------------
S, C, H, P, U, V, O = "sedan", "cupe", "hatchback", "pickup", "suv", "van", "otro"

MODELOS: dict[str, dict[str, str]] = {
    "Honda": {"Civic": S, "Accord": S, "Fit": H, "Insight": H, "Prelude": C, "CR-V": U, "HR-V": U,
              "Pilot": U, "Element": U, "Odyssey": V, "Ridgeline": P, "Del Sol": C, "S2000": C},
    "Toyota": {"Corolla": S, "Camry": S, "Yaris": H, "Prius": H, "Avalon": S, "Echo": S, "Celica": C,
               "Matrix": H, "Solara": C, "Tercel": S, "RAV4": U, "Highlander": U, "4Runner": U,
               "Sequoia": U, "Tacoma": P, "Tundra": P, "Sienna": V},
    "Nissan": {"Sentra": S, "Altima": S, "Versa": S, "Maxima": S, "Cube": H, "350Z": C, "370Z": C,
               "Leaf": H, "Rogue": U, "Murano": U, "Pathfinder": U, "Xterra": U, "Juke": U,
               "Frontier": P, "Titan": P, "Quest": V},
    "Ford": {"Focus": S, "Fusion": S, "Fiesta": S, "Taurus": S, "Mustang": C, "Crown Victoria": S,
             "Escort": S, "Contour": S, "Five Hundred": S, "Probe": C, "Escape": U, "Explorer": U,
             "Expedition": U, "Edge": U, "Flex": U, "F-150": P, "F-250": P, "Ranger": P,
             "Windstar": V, "Freestar": V, "Econoline": V, "Transit": V},
    "Chevrolet": {"Cruze": S, "Malibu": S, "Impala": S, "Cobalt": S, "Sonic": S, "Aveo": S,
                  "Spark": H, "Cavalier": S, "Camaro": C, "Corvette": C, "Monte Carlo": C, "Volt": H,
                  "HHR": O, "Equinox": U, "Tahoe": U, "Suburban": U, "Trailblazer": U, "Traverse": U,
                  "Silverado": P, "Colorado": P, "S-10": P, "Avalanche": P, "Express": V,
                  "Uplander": V},
    "Hyundai": {"Elantra": S, "Sonata": S, "Accent": S, "Azera": S, "Genesis": S, "Veloster": H,
                "Tiburon": C, "Tucson": U, "Santa Fe": U},
    "Kia": {"Forte": S, "Optima": S, "Rio": S, "Spectra": S, "Soul": H, "Sportage": U, "Sorento": U,
            "Sedona": V},
    "Mazda": {"Mazda3": S, "Mazda6": S, "Mazda2": H, "Protege": S, "MX-5 Miata": C, "RX-8": C,
              "CX-5": U, "CX-7": U, "CX-9": U, "Tribute": U, "MPV": V},
    "Subaru": {"Impreza": S, "Legacy": S, "WRX": S, "Outback": O, "Forester": U, "Crosstrek": U},
    "Volkswagen": {"Jetta": S, "Golf": H, "GTI": H, "Passat": S, "Beetle": C, "Tiguan": U,
                   "Touareg": U},
    "Dodge": {"Neon": S, "Avenger": S, "Charger": S, "Dart": S, "Caliber": H, "Stratus": S,
              "Intrepid": S, "Challenger": C, "Durango": U, "Journey": U, "Ram": P, "Dakota": P,
              "Grand Caravan": V, "Caravan": V},
    "Chrysler": {"200": S, "300": S, "Sebring": S, "PT Cruiser": H, "Town & Country": V,
                 "Pacifica": V},
    "Mitsubishi": {"Lancer": S, "Galant": S, "Mirage": H, "Eclipse": C, "Outlander": U},
    "Buick": {"LeSabre": S, "Century": S, "LaCrosse": S, "Lucerne": S, "Regal": S, "Park Avenue": S,
              "Enclave": U, "Rendezvous": U},
    "Pontiac": {"Grand Prix": S, "G6": S, "Grand Am": S, "Vibe": H, "Sunfire": C, "Bonneville": S,
                "G5": C},
    "Saturn": {"Ion": S, "Aura": S, "Vue": U},
    "Mercury": {"Grand Marquis": S, "Sable": S, "Milan": S, "Mountaineer": U},
    "Lexus": {"ES": S, "IS": S, "GS": S, "LS": S, "RX": U},
    "Acura": {"TL": S, "TSX": S, "RSX": C, "Integra": C, "ILX": S, "MDX": U, "RDX": U},
    "Infiniti": {"G35": S, "G37": S, "I35": S, "Q50": S, "FX35": U},
    "BMW": {"3 Series": S, "5 Series": S},
    "Mercedes-Benz": {"C-Class": S, "E-Class": S},
    "Scion": {"tC": C, "xB": H, "xD": H},
    "Volvo": {"S40": S, "S60": S, "S80": S},
    "Jeep": {"Cherokee": U, "Grand Cherokee": U, "Liberty": U, "Wrangler": U, "Compass": U,
             "Patriot": U},
    "GMC": {"Sierra": P, "Canyon": P, "Yukon": U, "Envoy": U, "Acadia": U, "Savana": V},
    "Cadillac": {"DeVille": S, "CTS": S, "DTS": S, "Escalade": U},
    "Lincoln": {"Town Car": S, "LS": S, "MKZ": S, "Navigator": U},
    "Mini": {"Cooper": H},
    "Fiat": {"500": H},
}

ALIAS_MARCA = {
    "chevy": "Chevrolet", "chevrolet": "Chevrolet", "vw": "Volkswagen", "volkswagen": "Volkswagen",
    "mercedes": "Mercedes-Benz", "mercedes benz": "Mercedes-Benz", "mercedes-benz": "Mercedes-Benz",
    "benz": "Mercedes-Benz", "bmw": "BMW", "gmc": "GMC", "mini": "Mini", "mini cooper": "Mini",
}
for _m in MODELOS:
    ALIAS_MARCA.setdefault(_m.lower(), _m)
ALIAS_MARCA.pop("mini", None)  # "mini van" no es la marca Mini; se usa "mini cooper"

# Alias de modelos -> (marca, modelo canónico). Las variantes de escritura más comunes.
ALIAS_MODELO: dict[str, tuple[str, str]] = {
    "crv": ("Honda", "CR-V"), "cr v": ("Honda", "CR-V"), "hrv": ("Honda", "HR-V"),
    "rav 4": ("Toyota", "RAV4"), "4 runner": ("Toyota", "4Runner"),
    "f150": ("Ford", "F-150"), "f 150": ("Ford", "F-150"), "f250": ("Ford", "F-250"),
    "crown vic": ("Ford", "Crown Victoria"), "s10": ("Chevrolet", "S-10"),
    "mazda 3": ("Mazda", "Mazda3"), "mazda3": ("Mazda", "Mazda3"), "3": ("Mazda", "Mazda3"),
    "mazda 6": ("Mazda", "Mazda6"), "mazda6": ("Mazda", "Mazda6"), "6": ("Mazda", "Mazda6"),
    "mazda 2": ("Mazda", "Mazda2"), "miata": ("Mazda", "MX-5 Miata"), "mx5": ("Mazda", "MX-5 Miata"),
    "mx-5": ("Mazda", "MX-5 Miata"), "rx8": ("Mazda", "RX-8"),
    "cx5": ("Mazda", "CX-5"), "cx7": ("Mazda", "CX-7"), "cx9": ("Mazda", "CX-9"),
    "pt cruiser": ("Chrysler", "PT Cruiser"), "town and country": ("Chrysler", "Town & Country"),
    "grand caravan": ("Dodge", "Grand Caravan"), "ram 1500": ("Dodge", "Ram"),
    "silverado 1500": ("Chevrolet", "Silverado"), "montecarlo": ("Chevrolet", "Monte Carlo"),
    "santa fe": ("Hyundai", "Santa Fe"), "santafe": ("Hyundai", "Santa Fe"),
    "lesabre": ("Buick", "LeSabre"), "grand marquis": ("Mercury", "Grand Marquis"),
    "town car": ("Lincoln", "Town Car"), "c class": ("Mercedes-Benz", "C-Class"),
    "c230": ("Mercedes-Benz", "C-Class"), "c240": ("Mercedes-Benz", "C-Class"),
    "c300": ("Mercedes-Benz", "C-Class"), "e350": ("Mercedes-Benz", "E-Class"),
    "325i": ("BMW", "3 Series"), "328i": ("BMW", "3 Series"), "330i": ("BMW", "3 Series"),
    "323i": ("BMW", "3 Series"), "525i": ("BMW", "5 Series"), "528i": ("BMW", "5 Series"),
    "530i": ("BMW", "5 Series"), "es300": ("Lexus", "ES"), "es330": ("Lexus", "ES"),
    "es350": ("Lexus", "ES"), "is250": ("Lexus", "IS"), "is300": ("Lexus", "IS"),
    "gs300": ("Lexus", "GS"), "rx350": ("Lexus", "RX"), "rx330": ("Lexus", "RX"),
    "350z": ("Nissan", "350Z"), "370z": ("Nissan", "370Z"), "g35": ("Infiniti", "G35"),
    "g37": ("Infiniti", "G37"), "grand prix": ("Pontiac", "Grand Prix"), "grand am": ("Pontiac", "Grand Am"),
    "park avenue": ("Buick", "Park Avenue"), "five hundred": ("Ford", "Five Hundred"),
    "monte carlo": ("Chevrolet", "Monte Carlo"), "del sol": ("Honda", "Del Sol"),
    "golf gti": ("Volkswagen", "GTI"), "new beetle": ("Volkswagen", "Beetle"),
}

# Modelos de una o dos letras o números: solo valen si aparece la marca (evita falsos positivos).
_MODELOS_AMBIGUOS = {"ES", "IS", "GS", "LS", "RX", "TL", "200", "300", "500", "3", "6", "Ram", "Rio",
                     "Ion", "Fit", "Edge", "Flex", "Leaf", "Cube", "Spark", "Sonic", "Aura",
                     "Express", "Transit", "Century", "Golf", "Soul", "Matrix", "Echo", "Escape",
                     "Element", "Insight", "Pilot", "Accent", "Avenger", "Charger", "Journey",
                     "Liberty", "Compass", "Patriot", "Milan", "Regal", "Sable", "Genesis",
                     "Pacifica", "Cooper", "Focus", "Fusion", "Legacy", "Outback", "Mirage",
                     "Eclipse", "Galant", "Neon", "Dart", "Caliber", "Ranger", "Explorer", "Titan",
                     "Frontier", "Quest", "Versa", "Rogue", "Sierra", "Canyon", "Yukon", "Envoy",
                     "Acadia", "Probe", "Contour", "Escort", "Tribute", "Vibe", "Sunfire", "Cruze",
                     "Colorado", "Equinox", "Traverse", "Volt", "Forte", "Optima",
                     "Spectra", "Sedona", "Azera", "Tucson", "Prelude", "Odyssey", "Passport"}

VERSIONES = ["EX-L", "EX", "LX", "DX", "Si", "SE", "LE", "XLE", "XSE", "CE", "S", "SV", "SL", "SR",
             "SR5", "GT", "LS", "LT", "LTZ", "SS", "SXT", "R/T", "GLS", "GL", "GLE", "Sport",
             "Base", "Touring", "Limited", "Premium", "Platinum", "Hybrid", "Type-S", "Type S",
             "ES", "XL", "XLT", "Titanium", "SEL", "SES", "Eco", "1LT", "2LT"]

CARROCERIA_TEXTO = [
    (r"\b(hatch\s*back|hatch|5\s*-?\s*door|5\s*puertas)\b", "hatchback"),
    (r"\b(coupe|coup[eé]|cup[eé]|2\s*-?\s*door|2\s*puertas|dos puertas)\b", "cupe"),
    (r"\b(sedan|sed[aá]n|4\s*-?\s*door|4\s*puertas|cuatro puertas)\b", "sedan"),
    (r"\b(pick\s*-?\s*up|pickup|troca|crew cab|extended cab|regular cab|ext cab)\b", "pickup"),
    (r"\b(suv|sport utility|camioneta suv)\b", "suv"),
    (r"\b(minivan|mini van|van|cargo van)\b", "van"),
    (r"\b(wagon|station wagon|convertible|descapotable)\b", "otro"),
]


def sin_acentos(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def _clave(t: str) -> str:
    return re.sub(r"\s+", " ", sin_acentos(t).lower().replace("-", " ").replace("_", " ")).strip()


def _patron_palabra(nombre: str) -> re.Pattern:
    partes = [re.escape(p) for p in re.split(r"[\s\-]+", nombre) if p]
    cuerpo = r"[\s\-]?".join(partes)
    # nombres de 1-2 letras (ES, IS, tC...) solo con mayúsculas exactas: "es" en español no es un Lexus
    flags = 0 if (len(nombre) <= 2 and nombre.isalpha()) else re.IGNORECASE
    return re.compile(r"(?<![A-Za-z0-9])" + cuerpo + r"(?![A-Za-z0-9])", flags)


# ---------------------------------------------------------------------------
# Normalizadores de valores que devuelven las APIs
# ---------------------------------------------------------------------------
def normalizar_marca(texto: str | None) -> str | None:
    if not texto:
        return None
    k = _clave(texto)
    if k in ALIAS_MARCA:
        return ALIAS_MARCA[k]
    return texto.strip().title() if texto.strip() else None


def normalizar_modelo(marca: str | None, texto: str | None) -> str | None:
    if not texto:
        return None
    k = _clave(texto)
    if marca in MODELOS:
        for nombre in MODELOS[marca]:
            if _clave(nombre) == k or _clave(nombre).replace(" ", "") == k.replace(" ", ""):
                return nombre
    if k in ALIAS_MODELO:
        return ALIAS_MODELO[k][1]
    for nombres in MODELOS.values():
        for nombre in nombres:
            if _clave(nombre) == k:
                return nombre
    return texto.strip()


def normalizar_transmision(texto: str | None) -> str | None:
    if not texto:
        return None
    t = _clave(texto).replace("/", "")
    if re.search(r"\b(manual|stick|standard|estandar|mt|m)\b", t) and "auto" not in t:
        return "manual"
    if re.search(r"\b(auto\w*|cvt|at|a|tiptronic|dsg|ecvt)\b", t):
        return "automatica"
    if re.search(r"\b\d\s*(speed|spd)\b", t):
        return "manual" if "auto" not in t else "automatica"
    return None


def normalizar_carroceria(texto: str | None) -> str | None:
    if not texto:
        return None
    t = _clave(texto)
    if "hatch" in t:
        return "hatchback"
    if "coupe" in t or "cupe" in t:
        return "cupe"
    if "sedan" in t:
        return "sedan"
    if "pickup" in t or "pick up" in t or "truck" in t or "crew cab" in t:
        return "pickup"
    if "suv" in t or "sport utility" in t or "crossover" in t:
        return "suv"
    if "van" in t:
        return "van"
    if t:
        return "otro"
    return None


def carroceria_tipica(marca: str | None, modelo: str | None) -> str | None:
    if marca in MODELOS and modelo in MODELOS[marca]:
        return MODELOS[marca][modelo]
    return None


# ---------------------------------------------------------------------------
# Extractores sobre texto libre
# ---------------------------------------------------------------------------
_NUM = r"\d{1,3}(?:[,.]\d{3})+|\d+(?:[.,]\d+)?"


def _a_numero(t: str, con_k: bool = False) -> float | None:
    t = t.strip().lower().replace(" ", "")
    mult = 1
    if t.endswith("k"):
        mult, t = 1000, t[:-1]
    if re.fullmatch(r"\d{1,3}([,.]\d{3})+", t):
        t = re.sub(r"[,.]", "", t)
    else:
        t = t.replace(",", ".")
    try:
        return float(t) * mult
    except ValueError:
        return None


_NUM_ESPACIOS = r"\d{1,3}(?: \d{3})+(?![\d,.])"   # "$ 2 300"
_PRECIO_DOLAR = re.compile(r"\$\s*(" + _NUM_ESPACIOS + "|" + _NUM + r")\s*(k\b)?", re.IGNORECASE)
_PRECIO_DOLAR_DESPUES = re.compile(r"(?<![\w$.,])(" + _NUM + r")\s*(k)?\s*\$(?!\s*\d)", re.IGNORECASE)  # "1800$"
_PRECIO_PALABRA = re.compile(
    r"(?:asking|price|precio|pido|vendo en|vendo por|lo vendo en|lo dejo en|cash|firm price|negociable en|por solo|"
    r"only|selling for|for only|obo|o\.b\.o\.?)\s*(?:is|es|de)?\s*:?\s*\$?\s*(" + _NUM + r")\s*(k\b)?", re.IGNORECASE)
_PRECIO_SUFIJO = re.compile(
    r"(?<![\w$.,])(" + _NUM + r")\s*(k\b)?\s*(?:obo|o\.b\.o|firm|cash|d[oó]lares|dollars|bucks|dlls|usd|or best offer|negociable)\b",
    re.IGNORECASE)
_PRECIO_MIL = re.compile(r"(?:precio|pido|vendo en|vendo por|lo dejo en)\s*:?\s*\$?\s*(\d{1,3}(?:[.,]\d)?)\s*mil\b(?!\s*millas)()",
                         re.IGNORECASE)
_CONTEXTO_NO_PRECIO = re.compile(r"(deposit|dep[oó]sito|down payment|enganche|a la semana|weekly|monthly|al mes|per month|/mo|/month|repair|reparaci|quote|cotizaci|spent|gast[eé]|invested|new tires|nuevas|worth|kbb|blue book|valued at)", re.IGNORECASE)
PRECIO_MINIMO_NORMAL = 150


def extraer_precio(texto: str) -> float | None:
    """Precio pedido. Acepta $2,300 / $2300 / $2.3k / 2.5k obo / OBO 1800 / 1800$ / 1500 dollars / 'asking 2500' /
    'precio: 2,300' / 'precio: 2 mil'.

    Un precio con $ menor a $150 ("$1") se devuelve tal cual solo si no hay otro: así la evaluación lo marca como
    precio absurdo en vez de "sin precio". "$0" da None.
    """
    bajo: float | None = None
    patrones = ((_PRECIO_DOLAR, 1, True), (_PRECIO_DOLAR_DESPUES, 1, True), (_PRECIO_PALABRA, 1, False),
                (_PRECIO_SUFIJO, 1, False), (_PRECIO_MIL, 1000, False))
    for patron, mult, con_signo in patrones:
        for m in patron.finditer(texto):
            n = _a_numero(m.group(1) + ("k" if m.group(2) else ""))
            if n is None:
                continue
            n *= mult
            despues = texto[m.end():m.end() + 25]
            antes = texto[max(0, m.start() - 15):m.start()]
            if re.match(r"\s*(k\s*)?\+?\s*(miles|mi\b|millas|km)", despues, re.IGNORECASE):
                continue
            if _CONTEXTO_NO_PRECIO.search(antes) or _CONTEXTO_NO_PRECIO.search(despues[:15]):
                continue
            if PRECIO_MINIMO_NORMAL <= n <= 200000:
                return float(round(n))
            if con_signo and 1 <= n < PRECIO_MINIMO_NORMAL and bajo is None:
                bajo = float(round(n))
    return bajo


_MILLAJE = re.compile(
    r"(" + _NUM + r")\s*(k)?\+?\s*(?:k\s*)?\+?\s*(?:miles|mi\b|millas|mil millas|millaje)(?!\s*(?:away|de distancia|from|de aqu))",
    re.IGNORECASE)
_MILLAJE_ETIQUETA = re.compile(
    r"(?:mileage|odometer|odo|millaje|kilometraje|miles|millas)\s*(?:is|es|de)?\s*[:\-]?\s*(" + _NUM + r")\s*(k)?",
    re.IGNORECASE)
_MIL_MILLAS = re.compile(r"(\d{2,3})\s*mil\s*millas", re.IGNORECASE)
# "2005 civic 99k": un número de 2-3 cifras con k, sin $ ni palabra de precio cerca, es el millaje.
_K_SUELTO = re.compile(r"(?<![\w$.,])(\d{2,3})\s*k\b\+?(?!\s*(?:obo|o\.b\.o|firm|cash|d[oó]lares|dollars|bucks|usd|neg))",
                       re.IGNORECASE)
_PRECIO_CERCA = re.compile(r"(\$|asking|price|precio|pido|cash|obo|selling for|vendo|for\s*$|por\s*$)", re.IGNORECASE)


def extraer_millaje(texto: str) -> int | None:
    m = _MIL_MILLAS.search(texto)
    if m:
        return int(m.group(1)) * 1000
    candidatos = []
    for patron in (_MILLAJE_ETIQUETA, _MILLAJE):
        for m in patron.finditer(texto):
            n = _a_numero(m.group(1) + ("k" if m.group(2) else ""))
            if n is None:
                continue
            if n < 1000 and not m.group(2):
                # "145 miles" casi nunca es el odómetro; "145k" sí.
                if patron is _MILLAJE_ETIQUETA and n >= 30:
                    n *= 1000  # "Mileage: 145" en Facebook suele ser miles
                else:
                    continue
            if 500 <= n <= 600000:
                candidatos.append((m.start(), int(n)))
        if candidatos:
            break
    if candidatos:
        return sorted(candidatos)[0][1]
    for m in _K_SUELTO.finditer(texto):
        n = int(m.group(1))
        if not 20 <= n <= 400:
            continue
        if _PRECIO_CERCA.search(texto[max(0, m.start() - 15):m.start()]):
            continue
        return n * 1000
    return None


def nombre_vehiculo(anio=None, marca: str | None = None, modelo: str | None = None, version: str | None = None) -> str:
    """'2006 Honda Civic LX'. Si el modelo ya trae la marca ('Mazda3') no la repite: '2006 Mazda3'."""
    partes = [str(anio)] if anio else []
    if marca and not (modelo and _clave(modelo).replace(" ", "").startswith(_clave(marca).replace(" ", ""))):
        partes.append(marca)
    partes += [p for p in (modelo, version) if p]
    return " ".join(partes)


_ANIO = re.compile(r"(?<![\d$,.])(19[89]\d|20[0-3]\d)(?![\d,])")
_ANIO_CORTO = re.compile(r"(?<![\w$])'(\d{2})\b")


def extraer_anio(texto: str, cerca_de: list[int] | None = None) -> int | None:
    limite = date.today().year + 1
    encontrados = [(m.start(), int(m.group(1))) for m in _ANIO.finditer(texto) if int(m.group(1)) <= limite]
    if cerca_de and encontrados:
        # el año que está justo antes de la marca o el modelo
        for pos in cerca_de:
            previos = [(pos - p, a) for p, a in encontrados if 0 <= pos - p <= 12]
            if previos:
                return min(previos)[1]
    if encontrados:
        return encontrados[0][1]
    m = _ANIO_CORTO.search(texto)
    if m:
        n = int(m.group(1))
        return 2000 + n if 2000 + n <= limite else 1900 + n
    return None


def extraer_marca_modelo(texto: str) -> tuple[str | None, str | None, list[int]]:
    """Devuelve (marca, modelo, posiciones) — posiciones sirven para buscar el año al lado."""
    marca, pos_marca = None, None
    for alias, nombre in sorted(ALIAS_MARCA.items(), key=lambda x: -len(x[0])):
        m = _patron_palabra(alias).search(texto)
        if m and (pos_marca is None or m.start() < pos_marca):
            marca, pos_marca = nombre, m.start()
    modelo, pos_modelo = None, None
    if marca:
        for nombre in sorted(MODELOS.get(marca, {}), key=len, reverse=True):
            m = _patron_palabra(nombre).search(texto)
            if m and (pos_modelo is None or m.start() < pos_modelo):
                modelo, pos_modelo = nombre, m.start()
        if not modelo:
            for alias, (mk, nombre) in ALIAS_MODELO.items():
                if mk != marca:
                    continue
                m = _patron_palabra(alias).search(texto)
                if m and (len(alias) > 1 or (pos_marca is not None and 0 <= m.start() - pos_marca <= len(marca) + 3)):
                    if pos_modelo is None or m.start() < pos_modelo:
                        modelo, pos_modelo = nombre, m.start()
    else:
        # sin marca: buscar modelos inconfundibles y deducir la marca
        mejores = []
        for mk, nombres in MODELOS.items():
            for nombre in nombres:
                if nombre in _MODELOS_AMBIGUOS or len(nombre) <= 3:
                    continue
                m = _patron_palabra(nombre).search(texto)
                if m:
                    mejores.append((m.start(), -len(nombre), mk, nombre))
        for alias, (mk, nombre) in ALIAS_MODELO.items():
            if len(alias) <= 2:
                continue
            m = _patron_palabra(alias).search(texto)
            if m:
                mejores.append((m.start(), -len(alias), mk, nombre))
        if mejores:
            mejores.sort()
            pos_modelo, _, marca, modelo = mejores[0]
    posiciones = [p for p in (pos_marca, pos_modelo) if p is not None]
    return marca, modelo, posiciones


def extraer_version(texto: str, modelo: str | None) -> str | None:
    if not modelo:
        return None
    for m in _patron_palabra(modelo).finditer(texto):
        resto = texto[m.end():m.end() + 30]
        palabras = re.findall(r"R/T|[A-Za-z0-9\-]+", resto, re.IGNORECASE)[:3]
        for p in palabras:
            for v in VERSIONES:
                if p.lower() == v.lower() and not (len(v) == 1 and p != v):
                    return v
    return None


_MANUAL = [
    r"\bmanual\s*(transmission|trans|tranny|gearbox)\b", r"\btransmisi[oó]n\s*(?:es\s*)?(manual|est[aá]ndar)\b",
    r"\b(trans|transmission|transmisi[oó]n)\s*[:\-]\s*(manual|standard|est[aá]ndar)\b",
    r"\bstick\s*shift\b", r"\bstick\b", r"\bstandard\s*(transmission|trans|shift)\b",
    r"\bes\s*est[aá]ndar\b", r"\bde\s*palanca\b", r"(?<!\w)est[aá]ndar(?!\w)(?!\s*(features|equipment|equipo))",
    r"\b[456]\s*-?\s*(speed|spd|sp|velocidades)\b(?!\s*(auto|autom))", r"\b[56]\s*mt\b",
    r"\bmanual\b(?!\s*(windows|locks|seats|mirrors|a/?c|ac\b|del|de\s+usuario|book))",
]
_SIN_MANUAL_DUENO = re.compile(r"(owner'?s\s*manual|owners\s*manual|manual\s*del\s*(usuario|propietario|due[nñ]o))", re.IGNORECASE)
_AUTOMATICA = [
    r"\bautomatic\b", r"\bauto\s*(trans|transmission)\b", r"\bautom[aá]tic[oa]\b", r"\bcvt\b",
    r"\b(trans|transmission|transmisi[oó]n)\s*[:\-]\s*auto", r"\btiptronic\b", r"\b[456]\s*-?\s*(speed|spd)\s*auto",
]


def extraer_transmision(texto: str) -> str | None:
    texto = _SIN_MANUAL_DUENO.sub(" ", texto)
    pos_m = min((m.start() for p in _MANUAL for m in re.finditer(p, texto, re.IGNORECASE)), default=None)
    pos_a = min((m.start() for p in _AUTOMATICA for m in re.finditer(p, texto, re.IGNORECASE)), default=None)
    if pos_m is None and pos_a is None:
        return None
    if pos_a is None:
        return "manual"
    if pos_m is None:
        return "automatica"
    return "manual" if pos_m < pos_a else "automatica"


def extraer_carroceria(texto: str) -> str | None:
    for patron, valor in CARROCERIA_TEXTO:
        if re.search(patron, texto, re.IGNORECASE):
            return valor
    return None


_VIN = re.compile(r"(?<![A-Z0-9])([A-HJ-NPR-Z0-9]{17})(?![A-Z0-9])")


def extraer_vin(texto: str, validar=None) -> tuple[str | None, bool]:
    """Busca un VIN de 17 caracteres. Devuelve (vin, digito_ok). Prefiere el que tenga dígito verificador bien."""
    candidatos = [m.group(1) for m in _VIN.finditer(texto.upper())]
    candidatos = [c for c in candidatos if re.search(r"\d", c) and re.search(r"[A-Z]", c)]
    if not candidatos:
        return None, False
    if validar:
        for c in candidatos:
            if validar(c):
                return c, True
    return candidatos[0], False


_ZIP = [
    re.compile(r"(?:zip(?:\s*code)?|c[oó]digo\s*postal|\bc\.?p\.?)\s*[:#]?\s*(\d{5})\b", re.IGNORECASE),
    re.compile(r"\b(?:TX|Texas)\s*,?\s*(\d{5})(?:-\d{4})?\b"),
    re.compile(r"\((\d{5})\)"),
]


def extraer_zip(texto: str) -> str | None:
    for patron in _ZIP:
        m = patron.search(texto)
        if m:
            return m.group(1)
    return None


_DISTANCIA = re.compile(r"(\d+(?:\.\d+)?)\s*(?:mi|miles|millas)\s*(?:away|de distancia|from you|de ti|de aqu[ií])", re.IGNORECASE)
_DISTANCIA_A = re.compile(r"\ba\s*(\d+(?:\.\d+)?)\s*(?:mi|millas)\b", re.IGNORECASE)


def extraer_distancia(texto: str) -> float | None:
    m = _DISTANCIA.search(texto) or _DISTANCIA_A.search(texto)
    return float(m.group(1)) if m else None


_NUMEROS_PALABRA = {"a": 1, "an": 1, "one": 1, "un": 1, "una": 1, "uno": 1, "two": 2, "dos": 2,
                    "three": 3, "tres": 3}
_HACE_EN = re.compile(r"(?:posted|listed|publicado|updated)?\s*(\d+|an?|one|two|three)\s*(minute|min|hour|hr|day|week|month)s?\s*ago", re.IGNORECASE)
_HACE_ES = re.compile(r"hace\s*(\d+|un|una|uno|dos|tres)\s*(minuto|hora|d[ií]a|semana|mes)(?:es|s)?", re.IGNORECASE)
_FECHA_POSTED = re.compile(r"(?:posted|publicado)\s*:?\s*(\d{4}-\d{2}-\d{2})", re.IGNORECASE)


def extraer_dias_publicado(texto: str, hoy: date | None = None) -> int | None:
    hoy = hoy or date.today()
    m = _FECHA_POSTED.search(texto)
    if m:
        try:
            return max(0, (hoy - datetime.strptime(m.group(1), "%Y-%m-%d").date()).days)
        except ValueError:
            pass
    for patron in (_HACE_EN, _HACE_ES):
        m = patron.search(texto)
        if m:
            cant = m.group(1).lower()
            n = int(cant) if cant.isdigit() else _NUMEROS_PALABRA.get(cant, 1)
            unidad = sin_acentos(m.group(2).lower())
            if unidad.startswith(("min", "hour", "hr", "hora")):
                return 0
            if unidad.startswith(("day", "dia")):
                return n
            if unidad.startswith(("week", "semana")):
                return n * 7
            if unidad.startswith(("month", "mes")):
                return n * 30
    return None


_NEGACION = re.compile(r"(not|no|never|nunca|isn'?t|is not|ni)\s*(a\s*)?$", re.IGNORECASE)


def extraer_estado_titulo(texto: str) -> str | None:
    """'limpio' | 'salvage' | 'rebuilt' | 'bonded' | 'sin_titulo' | None. Revisa negaciones simples."""
    t = texto
    malos = [
        (r"\b(salvage|salvaged|salvamento)\b(?!\s*(yard|parts|piezas))", "salvage"),
        (r"\b(rebuilt|reconstruido|rebuild)\b(?!\s*(engine|motor|trans\w*|tranny|carb\w*|alternator|starter|heads?|suspension|front|rear|caliper|axle))", "rebuilt"),
        (r"\bbonded\b", "bonded"),
        (r"\b(no title|without title|lost title|title lost|sin t[ií]tulo|no tengo t[ií]tulo|no tiene t[ií]tulo|title pending|mechanic'?s lien)\b", "sin_titulo"),
    ]
    for patron, valor in malos:
        for m in re.finditer(patron, t, re.IGNORECASE):
            antes = t[max(0, m.start() - 12):m.start()]
            if valor != "sin_titulo" and _NEGACION.search(antes):
                continue
            return valor
    if re.search(r"title\s*(status)?\s*:\s*(clean|clear)\b", t, re.IGNORECASE):
        return "limpio"
    if re.search(r"\b(clean title|clear title|t[ií]tulo limpio|title in hand|t[ií]tulo en mano|blue title|t[ií]tulo azul|clean tx title)\b", t, re.IGNORECASE):
        return "limpio"
    return None


_FOTO = re.compile(r"https?://\S+?\.(?:jpe?g|png|webp)(?:\?\S*)?", re.IGNORECASE)


def extraer_fotos(texto: str) -> list[str]:
    return list(dict.fromkeys(_FOTO.findall(texto)))


def primera_linea(texto: str, largo: int = 120) -> str:
    for linea in texto.splitlines():
        linea = linea.strip()
        if linea:
            return linea[:largo]
    return ""
