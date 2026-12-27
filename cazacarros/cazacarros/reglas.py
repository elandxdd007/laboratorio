"""Reglas de descarte y señales (positivas y de riesgo). Texto en inglés y español.

``descartes(a, config)`` -> motivos para NO comprar (lista vacía = pasa el filtro).
``senales(a)``           -> (señales positivas, señales de riesgo).

Cuidado con los falsos positivos (ver ``textos.py``): "water pump" no es inundación,
"no flood" no descarta, "rebuilt engine" no es título rebuilt, "new battery" no es falla.
"""

from __future__ import annotations

import csv
import re
from functools import lru_cache

from .config import DEFAULTS
from .modelos import Anuncio
from .normalizar import detectar_estado_titulo, nombre_carro, normalizar
from .reparaciones import detectar_fallas
from .textos import buscar, esta_negado, fragmento, limpiar, sin_citas

_C = re.compile

# --- Descartes -----------------------------------------------------------------------------
RX_INUNDACION = _C(
    r"\bflood(ed|ing|s)?\b(?! ?lights?)|\bflood (car|damage|title|vehicle)\b|\bwater ?damaged?\b|"
    r"\bhurricane\b|\bhuracan\b|\binundad[oa]s?\b|\binundacion\b|\bsubmerged\b|\bhigh water\b|"
    r"\bse (mojo|inundo)\b|\bmojado por dentro\b|\ble entro agua\b|\bwater (got )?(in|inside|into) (the )?(car|cabin|interior|floor|engine)\b"
)
RX_AGUA = _C(r"\bwater\b|\bagua\b")
# Si la cláusula habla del sistema de enfriamiento u otra cosa inocente, "water/agua" no es inundación.
RX_AGUA_INOCENTE = _C(
    r"pump|bomba|temp|hose|manguera|outlet|neck|jacket|proof|resistant|bottle|botella|coolant|"
    r"anticongelante|refrigerante|radiat|radiador|overheat|calienta|thermostat|termostato|heater|"
    r"calefaccion|washer|wiper|limpia|spots|based|repellent|cooled|distilled|destilada|dulce|"
    r"reservoir|deposito de|tanque|ice|drink|tomar"
)
_CORTE = _C(r"[.;!?\n,|]")

RX_ESTRUCTURAL = _C(
    r"\bframe (damage|damaged|is bent|bent|is rusted|rusted|rust(ed)? (out|through)|rot)\b|\bbent frame\b|"
    r"\bstructural (damage|issues?|problems?)\b|\bunibody (damage|bent)\b|\bdano estructural\b|"
    r"\bchasis (doblado|danado|torcido|roto)\b|\brotted frame\b|\bcrushed (roof|pillar)\b"
)
RX_AIRBAGS = _C(
    r"\b(air ?bags?|srs) (were |have |has |all |both |already )?(deployed|went off|blown|popped|exploded|came out)\b|"
    r"\bdeployed (air ?bags?)\b|\bbolsas? de aire (activadas|desplegadas|explotaron|reventadas|salieron|abiertas)\b|"
    r"\b(salieron|explotaron|se abrieron) las bolsas\b|\bairbags? (activados|desplegados|explotaron|abiertos)\b"
)
_NO_MOTOR = r"(?! (mounts?|light|sensors?|oil|covers?|fan|harness|wiring|computer|ecu|codes?|bay))"
RX_MOTOR = _C(
    rf"\b(blown|seized|locked up|dead|bad|knocking|cracked|broken) (engine|motor|block){_NO_MOTOR}\b|"
    r"\b(engine|motor) (is |has )?(blown|seized|locked( up)?|knock\w*|dead|bad|gone|shot|"
    r"needs (to be )?(replaced|rebuilt)|has a knock)\b|\brod knock\w*\b|\b(threw|thrown) a? ?rod\b|\bspun (a )?bearing\b|"
    r"\bcracked block\b|\bneeds? (a )?(new |rebuilt |used )?(engine|motor)\b(?! (mounts?|light|oil))|"
    r"\bmotor (fundido|desbielado|desvielado|danado|tronado|pegado|malo|no sirve|desarmado)\b|"
    r"\bse (fundio|desbielo|tron[oa]) (el )?motor\b|\bno compression\b|\blow compression\b|\bsin compresion\b|"
    r"\bengine (is )?(apart|disassembled|out of the car)\b"
)
RX_TRANSMISION = _C(
    r"\b(bad|blown|slipping|broken|dead|failing|shot) (transmission|trans|tranny)\b|"
    r"\b(transmission|trans|tranny) (is |went |has )?(bad|out|slip\w*|gone|shot|blown|broken|dead|failing|going out|"
    r"needs (to be )?(replaced|rebuilt)|wont shift|doesnt shift|not shifting|jerks|hard shift\w*|problems?|issues?)\b|"
    r"\bneeds? (a )?(new |rebuilt |used )?(transmission|tranny)\b|\bno reverse\b|"
    r"\b(wont|doesnt|does not|will not) go (into|in) (gear|reverse|drive)\b|\bno (drive|reverse) gear\b|"
    r"\b(transmision|trasmision|caja) (danada|mala|patina|no sirve|tronada|fallando|quebrada)\b|"
    r"\bno (tiene|agarra|entra) (la )?(reversa|drive|cambios)\b"
)
RX_NO_DUENO = _C(
    r"\bnot in my name\b|\btitle (is )?not in (my|his|her) name\b|\bopen title\b|\bjumped title\b|\btitle jump\w*\b|"
    r"\bskip(ped)? title\b|\btitle (is )?(still )?in (my )?(friends?|brothers?|cousins?|uncles?|dads?|moms?|fathers?|"
    r"mothers?|sisters?|exs?|ex|previous owners?|grandmas?|grandpas?|aunts?|boyfriends?|girlfriends?|"
    r"sons?|daughters?|someone elses?|another persons?)( name)?\b|\bno esta a mi nombre\b|\btitulo abierto\b|"
    r"\b(titulo|carro|title) (esta )?a nombre de (otra persona|otro|mi (hermano|hermana|primo|prima|tio|tia|papa|"
    r"mama|amigo|amiga|ex))\b|\bnunca lo (pase|puse) a mi nombre\b|\bnever (put|transferred|got) (it |the title )?(in|into|to) my name\b|"
    r"\bsigned (title )?(by|from) (the )?(previous|last|prior|original) owner\b|\bsigned over title\b|\btitle signed off\b|"
    r"\bselling (it |this |this car |the car )?for (a |my )?(friend|family( member)?|relative|neighbou?r|brother|sister|"
    r"dad|mom|father|mother|cousin|uncle|aunt|grand\w*|boss|client|coworker|son|daughter)\b|"
    r"\btitle (is )?(still )?in (his|her|their) name\b|"
    r"\bmy (friends?|brothers?|sisters?|cousins?|uncles?|aunts?|dads?|moms?|fathers?|mothers?|grandmas?|grandpas?|"
    r"neighbou?rs?|sons?|daughters?) (car|vehicle|civic|corolla|accord|camry)\b|"
    r"\b(car|it) belongs to my (friend|brother|sister|cousin|uncle|aunt|dad|mom|father|mother|grand\w*|neighbou?r)\b|"
    r"\bvendo (el carro )?(por|de) (un|una|mi) (amig[oa]|herman[oa]|prim[oa]|ti[oa]|papa|mama|vecin[oa]|cunad[oa]|"
    r"suegr[oa]|abuel[oa]|jefe)\b|\bes (el carro )?de mi (herman[oa]|prim[oa]|ti[oa]|papa|mama|amig[oa]|abuel[oa]|"
    r"cunad[oa]|vecin[oa])\b"
)
RX_ESTAFA = _C(
    r"(?<!carbon )\bdeposits?\b|\bdeposito\b(?! de (refrigerante|agua|anticongelante|aceite|gasolina|combustible|limpia\w*|liquido))|\bshipping only\b|\b(will|can|only) ship\b|\bshipped to you\b|"
    r"\b(cant|cannot|can not|unable to) (show|meet|be seen)\b|\bno (viewing|inspections?|showings?)\b|"
    r"\bgift ?cards?\b|\btarjetas? de regalo\b|"
    r"\b(zelle|cash ?app|venmo|paypal|wire transfer|western union|moneygram|crypto|bitcoin)( payment)? "
    r"(first|only|before|upfront|up front|in advance)\b|\bpay (first|upfront|up front|in advance|before (seeing|viewing|delivery|pickup))\b|"
    r"\bescrow\b|\bebay (vehicle purchase )?protection\b|\b(im|i am|currently) (deployed|stationed|overseas|out of (the )?(country|state))\b|"
    r"\bmilitary (deployment|deployed)\b|\b(transport|shipping|delivery) (company|agent)\b|\bno puedo (mostrar|ensenar)(lo)?\b|"
    r"\b(mandar|mandame|enviar|enviame) (un |el )?deposito\b|\bpago (por )?adelantado\b|\bapartar? con\b"
)
RX_PARTES = _C(r"\bparts (car|only)\b|\bfor parts\b|\bpara (partes|piezas)\b|\bparting (it )?out\b")

# --- Señales positivas ---------------------------------------------------------------------
RX_FUNCIONA = _C(
    r"\bruns (and|&|n) drives\b|\bruns (great|good|fine|strong|well|perfect|excellent|like new)\b|"
    r"\bdrives (great|good|fine|well|perfect|excellent)\b|\bdaily (driver|driven)\b|\bdriven daily\b|"
    r"\bdrive it (anywhere|home)\b|\b(anda|camina|corre|funciona|jala|maneja) (bien|perfecto|excelente|al 100)\b|"
    r"\blo manejo (diario|a diario|todos los dias)\b|\bmotor y (transmision|caja) (bien|perfectos?|excelentes?|buenos?|al 100)\b|"
    r"\bengine and (transmission|trans) (are |run )?(good|great|strong|perfect|solid)\b|\bruns\s*(\.|!|$)"
)
RX_CARROCERIA_SANA = _C(
    r"\bno rust\b|\brust ?free\b|\bclean body\b|\bbody (is )?(clean|straight|good|great|solid|excellent|perfect|nice)\b|"
    r"\bstraight body\b|\bpaint (is )?(good|great|shiny|clean|excellent|original|nice)\b|\b(good|great|original|shiny) paint\b|"
    r"\bno (dents|dings|accidents?|body damage)\b|\bnever (been )?(wrecked|in an accident)\b|\baccident free\b|"
    r"\bsin (golpes|oxido|choques|abolladuras)\b|\bpintura (buena|original|bien|excelente)\b|"
    r"\bcarroceria (buena|bien|sana|limpia|derecha)\b|\bnunca (chocado|ha sido chocado)\b"
)
RX_INTERIOR_SUCIO = _C(
    r"\bdirty\b|\bneeds? (a )?(good |deep |little |some )?(cleaning|clean ?up|detail\w*|wash)\b|"
    r"\binterior (is |needs )?(dirty|messy|stained|rough|worn)\b|\bstain(s|ed)\b|\bsmells? (like )?(smoke|cigarettes?|dogs?|pets?)\b|"
    r"\bsmoker\b|\b(pet|dog|cat) hair\b|\bsuci[oa]\b|\bnecesita (una )?(limpieza|lavada|lavadita)\b|\bmanchas?\b|\bmanchad[oa]\b|"
    r"\bolor a (cigarro|tabaco|perro)\b|\bexcuse the (mess|dirt)\b|\bdusty\b|\bdescuidado\b"
)
RX_FOTOS_MALAS = _C(
    r"\b(bad|blurry|dark|old|crappy|poor) (pics|pictures|photos|fotos)\b|\bpics? (dont|do not) do (it )?justice\b|"
    r"\bexcuse the (pics|pictures|photos)\b|\bfotos (malas|feas|borrosas)\b|\bpictures (are )?(old|bad)\b|"
    r"\bneeds? (a )?wash\b|\bsucio por fuera\b|\bnecesita lavada\b"
)
RX_TITULO_SUYO = _C(
    r"\b(clean )?(title|titulo) (is )?(in (my|hand)|on hand)( name)?\b|\bin my name\b|\btitulo (limpio |azul )?a mi nombre\b|"
    r"\btitulo en mano\b|\bclean title in (my name|hand)\b|\btitle in hand\b"
)
RX_MOTIVADO = _C(
    r"\bmust (sell|go)\b|\bneeds? (it |this car )?(to be )?gone\b|\bneeds? to sell\b|\bhave to sell\b|\bgotta go\b|"
    r"\bmoving\b(?! (parts|forward|on))|\brelocat\w*\b|\bleaving (the )?(country|state|town)\b|\bobo\b|\bo\.b\.o\b|"
    r"\bor best offer\b|\bmake (me )?(an |a |your )?offers?\b|\bbest offer\b|\bprice (drop|dropped|reduced|lowered)\b|"
    r"\breduced\b|\bnegotiable\b|\bneg\b|\burgent\w*\b|\bquick sale\b|\bcash talks\b|\bme mudo\b|\bnecesito venderlo\b|"
    r"\bnecesito vender\b|\bse va hoy\b|\bacepto ofertas\b|\bescucho ofertas\b|\bnegociable\b|\brebajado\b|\burge\b|"
    r"\bbaje (el )?precio\b|\bdivorce\b|\b(got|bought) a new car\b|\bdont need it\b|\bno lo necesito\b|\bya no lo uso\b"
)

# --- Señales de riesgo ---------------------------------------------------------------------
RX_NO_ANDA = _C(
    r"\b(doesnt|does not|wont|will not|dont) (start|crank|turn over|run|drive)\b|\bnot (starting|running|drivable|driveable)\b|"
    r"\bnon[- ]?runn(er|ing)\b|\bno (arranca|prende|enciende|camina|anda)\b|\bneeds? (to be )?tow\w*\b|\btow (it )?away\b|"
    r"\b(has|must) to be towed\b|\bmust be towed\b|\bbring a (trailer|tow)\b"
)
RX_HUMO = _C(r"\b(white|blue|black|gray|grey) smoke\b|\bsmokes\b|\bburns oil\b|\bhumo (blanco|azul|negro)\b|\bquema aceite\b|\btira humo\b|\bhumea\b")
RX_CALIENTA = _C(r"\boverheat\w*\b|\bse (sobre)?calienta\b|\bruns hot\b")
RX_GOLPES = _C(
    r"\brust(y|ed|ing)?\b|\bdents?\b|\bdinged\b|\bfender bender\b|\baccidents?\b|\bwreck(ed)?\b|\bhail( damage)?\b|"
    r"\bbody damage\b|\b(front|rear|side) (end )?damage\b|\bchoque\b|\bchocad[oa]\b|\bgolpes?\b|\bgolpead[oa]\b|\boxido\b|"
    r"\bgranizo\b|\bclear ?coat (is )?(peel\w*|fad\w*|gone)\b|\bpeeling (paint|clear ?coat)\b|\bpaint (is )?(faded|peeling|bad)\b"
)
RX_HUMEDAD = _C(
    r"\bmold\w*\b|\bmildew\b|\bmusty\b|\bmoho\b|\bolor a humedad\b|\bhumedad\b|\bdamp\b|\bwet (carpets?|floors?|seats?)\b|"
    r"\bcarpets? (is |are )?wet\b|\balfombra mojada\b"
)
RX_ODOMETRO = _C(
    r"\btmu\b|\btrue mileage unknown\b|\bodometer (is )?(broken|rollback|rolled back|not (working|actual)|replaced)\b|"
    r"\bnot actual (miles|mileage)\b|\bmileage (is )?(unknown|exempt)\b|\bmillaje (desconocido|no real)\b|\bexempt mileage\b"
)
RX_ESPECIAL_MECANICO = _C(r"\bmechanics? special\b|\bproject car\b|\bneeds? (some |a lot of )?work\b|\bpara mecanico\b|\bnecesita trabajo\b")
# Cónyuge: es común y se arregla con la firma de los dos; es riesgo, no descarte.
RX_VENDE_OTRO = _C(
    r"\btitle (is )?in (my )?(wifes?|husbands?|spouses?)( name)?\b|\ba nombre de mi (esposa|esposo)\b|"
    r"\b(my )?(wifes?|husbands?) (car|name)\b"
)
RX_SIN_PRUEBA = _C(r"\bno test drives?\b|\bno (presto|doy) (el carro para )?prueba\b|\bsin prueba de manejo\b")
RX_LUCES = _C(r"\b(check engine|engine|abs|airbag|air bag|srs|traction|oil|battery|tpms) (warning )?lights?\b|\bluz (de|del) (motor|check engine|abs|airbag|aceite)\b")


# Fuentes cuyo anuncio llega pegado a mano: la cantidad de fotos no es la real.
FUENTES_SIN_FOTOS_CONFIABLES = {"manual", "craigslist", "offerup", "facebook", "otro"}


def _texto(a: Anuncio) -> str:
    return limpiar(f"{a.titulo}\n{a.texto}")


def _primera(t: str, rx: re.Pattern, **kw) -> str | None:
    ms = buscar(t, rx, **kw)
    return fragmento(t, ms[0]) if ms else None


def mencion_agua(t: str) -> str | None:
    """Fragmento si hay inundación o cualquier mención de agua que no sea del sistema de enfriamiento."""
    frag = _primera(t, RX_INUNDACION)
    if frag:
        return frag
    for m in RX_AGUA.finditer(t):
        if esta_negado(t, m.start(), m.end()):
            continue
        ini = 0
        for c in _CORTE.finditer(t[:m.start()]):
            ini = c.end()
        fin_m = _CORTE.search(t, m.end())
        clausula = t[ini:fin_m.start() if fin_m else len(t)]
        if RX_AGUA_INOCENTE.search(clausula):
            continue
        return fragmento(t, m)
    return None


def _dinero(x: float) -> str:
    return f"${x:,.0f}"


def descartes(a: Anuncio, config: dict | None = None, valor_mercado: float | None = None,
              citar: bool = True) -> list[str]:
    """Motivos de descarte (en español, con el pedacito de texto que lo disparó).
    ``citar=False``: sin fragmentos del anuncio, solo la descripción genérica (fuentes como Marketcheck)."""
    cfg = config or DEFAULTS
    n = normalizar(a)
    t = _texto(n)
    motivos: list[str] = []

    estado = n.estado_titulo or detectar_estado_titulo(t)
    nombres_titulo = {"salvage": "Título salvage", "rebuilt": "Título rebuilt (reconstruido)",
                      "bonded": "Título bonded", "sin_titulo": "Sin título"}
    if estado in nombres_titulo:
        motivos.append(nombres_titulo[estado])

    frag = mencion_agua(t)
    if frag:
        motivos.append(f"Inundación o mención de agua: «{frag}»")
    frag = _primera(t, RX_ESTRUCTURAL)
    if frag:
        motivos.append(f"Daño estructural: «{frag}»")
    frag = _primera(t, RX_AIRBAGS)
    if frag:
        motivos.append(f"Airbags desplegados: «{frag}»")
    if cfg.get("descartar_motor_transmision", True):
        frag = _primera(t, RX_MOTOR)
        if frag:
            motivos.append(f"Motor dañado: «{frag}»")
        frag = _primera(t, RX_TRANSMISION)
        if frag:
            motivos.append(f"Transmisión dañada: «{frag}»")
    frag = _primera(t, RX_NO_DUENO)
    if frag:
        motivos.append(f"El vendedor no es el dueño del título: «{frag}»")
    frag = _primera(t, RX_ESTAFA)
    if frag:
        motivos.append(f"Señal de estafa: «{frag}»")

    if n.precio is not None:
        # Con citar=False (Marketcheck) los motivos no repiten el precio del anuncio.
        minimo = float(cfg.get("precio_min_creible", 300))
        maximo = float(cfg["precio_max"])
        if n.es_subasta:
            pass      # en subastas la puja actual baja es normal: ni "relleno" ni "precio absurdo"
        elif n.precio < minimo:
            motivos.append(f"Precio no creíble ({_dinero(n.precio)}): de relleno o estafa" if citar
                           else "Precio no creíble: de relleno o estafa")
        elif valor_mercado and n.precio < float(cfg.get("fraccion_precio_estafa", 0.25)) * valor_mercado:
            motivos.append(f"Precio absurdo: {_dinero(n.precio)} contra {_dinero(valor_mercado)} de mercado "
                           f"(posible estafa)" if citar else
                           "Precio absurdo frente al mercado (posible estafa)")
        if n.precio > maximo:
            motivos.append(f"Precio {_dinero(n.precio)} por encima del máximo {_dinero(maximo)}" if citar
                           else f"Precio por encima del máximo {_dinero(maximo)}")

    carrocerias = [c.lower() for c in cfg.get("carrocerias", [])]
    if n.carroceria and carrocerias and n.carroceria not in carrocerias:
        nombres = {"pickup": "pickup", "suv": "SUV", "van": "van", "otro": "carrocería no buscada"}
        motivos.append(f"Tipo de carro no buscado: {nombres.get(n.carroceria, n.carroceria)}")

    if n.distancia_millas is not None and n.distancia_millas > float(cfg["radio_millas"]):
        motivos.append(f"Fuera del radio: {n.distancia_millas:.0f} millas (máximo {cfg['radio_millas']})")
    return motivos if citar else [sin_citas(m) for m in motivos]


@lru_cache(maxsize=8)
def _modelos_faciles(ruta: str) -> dict[tuple[str, str], str]:
    tabla = {}
    try:
        with open(ruta, encoding="utf-8-sig", newline="") as fh:
            for fila in csv.DictReader(fh):
                marca, modelo = limpiar(fila.get("marca")).strip(), limpiar(fila.get("modelo")).strip()
                if marca and modelo:
                    tabla[(marca, modelo)] = (fila.get("nota") or "").strip()
    except FileNotFoundError:
        pass
    return tabla


def es_modelo_facil(a: Anuncio, config: dict | None = None) -> tuple[bool, str]:
    cfg = config or DEFAULTS
    from .config import resolver_ruta
    tabla = _modelos_faciles(resolver_ruta(str(cfg.get("modelos_faciles", DEFAULTS["modelos_faciles"]))))
    clave = (limpiar(a.marca).strip(), limpiar(a.modelo).strip())
    if clave in tabla:
        return True, tabla[clave]
    return False, ""


def senales(a: Anuncio, config: dict | None = None, citar: bool = True) -> tuple[list[str], list[str]]:
    """(positivas, riesgo). Las positivas suben el puntaje; las de riesgo lo bajan.
    ``citar=False``: sin fragmentos del anuncio (fuentes como Marketcheck)."""
    cfg = config or DEFAULTS
    n = normalizar(a)
    t = _texto(n)
    pos: list[str] = []
    riesgo: list[str] = []

    # Positivas
    no_anda = _primera(t, RX_NO_ANDA, negable=False)
    if not no_anda and _primera(t, RX_FUNCIONA):
        pos.append("Funciona y se puede manejar")
    if _primera(t, RX_CARROCERIA_SANA):
        pos.append("Carrocería y pintura sanas")
    if _primera(t, RX_INTERIOR_SUCIO):
        pos.append("Interior sucio o descuidado (se arregla con limpieza; espanta a otros compradores)")
    try:
        fallas = detectar_fallas(n.texto + "\n" + n.titulo, cfg.get("tabla_fallas"))
    except (OSError, ValueError):
        fallas = []
    baratas = [f for f in fallas if not f["grave"] and f["costo_piezas"] <= 200 and f["dificultad"] <= 3]
    if baratas:
        lista = ", ".join(f"{f['nombre'].lower()} (~{_dinero(f['costo_piezas'])})" for f in baratas[:3])
        pos.append(f"Falla barata de arreglar con mano de obra propia: {lista}")
    titulo_suyo = _primera(t, RX_TITULO_SUYO)
    if n.estado_titulo == "limpio" and titulo_suyo:
        pos.append("Título limpio a nombre del vendedor")
    elif n.estado_titulo == "limpio":
        pos.append("Título limpio (confirmar que esté a nombre del vendedor)")
    elif titulo_suyo:
        pos.append("Título a nombre del vendedor (confirmar que sea limpio)")
    facil, nota = es_modelo_facil(n, cfg)
    if facil:
        pos.append(f"Modelo fácil de reparar, piezas baratas y buena reventa: {nombre_carro(n.marca, n.modelo)}"
                   + (f" ({nota})" if nota else ""))
    if n.transmision == "manual":
        pos.append("Transmisión manual (menos competencia, mecánica simple)")
    motivado = []
    if _primera(t, RX_MOTIVADO):
        motivado.append("lo dice el anuncio")
    dias_min = int(cfg.get("dias_motivado", 21))
    if n.dias_publicado is not None and n.dias_publicado >= dias_min:
        motivado.append(f"publicado hace {n.dias_publicado} días")
    anterior = n.datos_extra.get("precio_anterior") or n.datos_extra.get("precio_original")
    try:
        if anterior and n.precio is not None and float(anterior) > n.precio:
            motivado.append(f"bajó de {_dinero(float(anterior))} a {_dinero(n.precio)}" if citar
                            else "bajó el precio")
    except (TypeError, ValueError):
        pass
    if motivado:
        pos.append("Vendedor motivado: " + "; ".join(motivado))
    # En el modo manual (texto pegado) no sabemos cuántas fotos tiene el anuncio: no cuenta como señal.
    fotos_confiables = not (n.datos_extra.get("modo") == "manual"
                            or (n.fuente or "").lower() in FUENTES_SIN_FOTOS_CONFIABLES)
    if fotos_confiables and not n.fotos:
        pos.append("Sin fotos (menos competencia: pedí fotos o andá a verlo)")
    elif fotos_confiables and len(n.fotos) <= 3:
        pos.append(f"Pocas fotos ({len(n.fotos)}): menos competencia")
    if _primera(t, RX_FOTOS_MALAS):
        pos.append("Fotos malas o carro sucio por fuera (menos competencia)")

    # Riesgo
    if no_anda:
        riesgo.append(f"No arranca o no se puede manejar: «{no_anda}» (ir con batería, escáner y plan de grúa)")
    frag = _primera(t, RX_HUMO)
    if frag:
        riesgo.append(f"Humo o consumo de aceite: «{frag}»")
    frag = _primera(t, RX_CALIENTA)
    if frag:
        riesgo.append(f"Se calienta (puede ser junta de culata): «{frag}»")
    frag = _primera(t, RX_GOLPES)
    if frag:
        riesgo.append(f"Golpes, óxido o pintura dañada: «{frag}»")
    frag = _primera(t, RX_HUMEDAD)
    if frag:
        riesgo.append(f"Olor a humedad o moho (posible inundación, revisar a fondo): «{frag}»")
    frag = _primera(t, RX_ODOMETRO)
    if frag:
        riesgo.append(f"Millaje no real o desconocido (baja la reventa): «{frag}»")
    frag = _primera(t, RX_PARTES)
    if frag:
        riesgo.append(f"Se ofrece para partes: «{frag}»")
    frag = _primera(t, RX_ESPECIAL_MECANICO)
    if frag:
        riesgo.append(f"'Especial de mecánico': suele tener más fallas de las que dice («{frag}»)")
    frag = _primera(t, RX_VENDE_OTRO)
    if frag:
        riesgo.append(f"El título está a nombre del cónyuge: tienen que firmar los dos («{frag}»)")
    frag = _primera(t, RX_SIN_PRUEBA, negable=False)
    if frag:
        riesgo.append(f"No deja hacer prueba de manejo: «{frag}»")
    frag = _primera(t, RX_LUCES)
    if frag:
        riesgo.append(f"Luz encendida en el tablero: «{frag}»")
    graves = [f for f in fallas if f["grave"]]
    for f in graves:
        riesgo.append(f"Falla grave: {f['nombre'].lower()} («{f['evidencia']}»)")
    if n.vendedor == "dealer":
        riesgo.append("Vende un dealer: menos margen y posibles cargos de documentación")
    if n.millaje is not None and n.millaje >= int(cfg.get("millaje_alto", 200000)):
        riesgo.append(f"Millaje alto ({n.millaje:,} millas)")
    if n.es_subasta:
        riesgo.append("Subasta: no se puede probar, puede exigir licencia o bróker y cobra tarifas")
    if not n.vin:
        riesgo.append("Sin VIN: pedirlo antes de ir (recalls, título e historial)")
    if n.precio is None:
        riesgo.append("Sin precio en el anuncio")
    if n.millaje is None:
        riesgo.append("Sin millaje en el anuncio")
    if n.anio is None:
        riesgo.append("Sin año en el anuncio")
    if n.carroceria is None:
        riesgo.append("Carrocería desconocida: confirmar que no sea SUV, pickup ni van")
    if not citar:
        pos, riesgo = [sin_citas(x) for x in pos], [sin_citas(x) for x in riesgo]
    return pos, riesgo
