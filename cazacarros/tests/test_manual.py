"""Pruebas del modo manual: textos pegados realistas (inglés y español) de Craigslist, OfferUp y Facebook.

Los anuncios son inventados para la prueba (no son de personas reales). Ninguna prueba descarga el enlace.
"""
import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apoyo_fuentes import RedFalsa, asegurar_modelos  # noqa: E402

asegurar_modelos()
from cazacarros.fuentes import _texto as T  # noqa: E402
from cazacarros.fuentes import manual  # noqa: E402
from cazacarros.fuentes.nhtsa import digito_verificador  # noqa: E402


def vin_con_digito(sin_digito: str) -> str:
    """Pone el dígito verificador correcto en la posición 9."""
    v = sin_digito[:8] + "0" + sin_digito[9:]
    return v[:8] + digito_verificador(v) + v[9:]


CRAIGSLIST_EN = """2007 Honda Civic LX - $2,300 (Houston)

condition: fair
fuel: gas
odometer: 189000
title status: clean
transmission: automatic

Runs and drives good, AC blows cold. Interior dirty, needs detail. Check engine light on (O2 sensor).
Must sell, moving out of state. OBO.
posted: 2026-12-20 10:15"""

FACEBOOK_EN = """$1,800
2004 Toyota Corolla CE
Listed 3 weeks ago in Houston, TX
Driven 212,000 miles
Manual transmission
Exterior color: Silver
Seller's description
Stick shift, runs great, cold AC. Small dent on rear bumper. Clean title. $1800 firm, cash only. No trades."""

OFFERUP_ES = """Honda Accord 2003 en venta
$2,000
Vendo mi Honda Accord 2003 EX, 4 puertas, motor V6, 165 mil millas. Título limpio a mi nombre.
La transmisión patina un poco cuando está fría. Interior sucio. Precio negociable. Zip 77002"""

CRAIGSLIST_ES = """Se vende Nissan Sentra 2006 estándar - $1,500 (Houston)
Carro en buen estado, corre bien, aire frío. Necesita frenos y una batería. 178,000 millas.
Título limpio. Urge vender por mudanza, acepto ofertas. Solo efectivo."""

ESTAFA_SALVAGE = """2012 Chevy Cruze LT sedan $900
Salvage title, front end damage, airbags deployed. 98k miles. Automatic.
Need $200 deposit to hold it, I'm out of the country so can't show it."""

FACEBOOK_ES = """$2,200 · Ford Focus SE 2011
Publicado hace 2 días en Houston, TX
Conducido 130,000 millas
Transmisión automática
Descripción del vendedor
Le falla el aire acondicionado, todo lo demás bien. Pintura buena. Título azul a mi nombre. A 8 millas de ti."""

OFFERUP_EN_REBUILT = """Honda Fit Sport 2009
Houston, TX
Condition: Used (normal wear)
Asking 2400. Automatic, 156k miles, minor scratches. Rebuilt title."""


class TestTextosPegados(unittest.TestCase):
    def setUp(self):
        self.red = RedFalsa({})  # si alguien intenta descargar el enlace, la prueba falla
        self.red.__enter__()

    def tearDown(self):
        self.red.__exit__(None, None, None)
        self.assertEqual(self.red.pedidos, [], "el modo manual no debe salir a internet")

    def test_1_craigslist_ingles(self):
        url = "https://houston.craigslist.org/cto/d/houston-2007-honda-civic-lx/7801234567.html"
        a = manual.desde_texto(CRAIGSLIST_EN, url)
        self.assertEqual(a.fuente, "craigslist")
        self.assertEqual(a.id_fuente, "7801234567")
        self.assertEqual(a.url, url)
        self.assertEqual(a.titulo, "2007 Honda Civic LX - $2,300 (Houston)")
        self.assertEqual(a.precio, 2300)
        self.assertEqual((a.anio, a.marca, a.modelo, a.version), (2007, "Honda", "Civic", "LX"))
        self.assertEqual(a.millaje, 189000)
        self.assertEqual(a.transmision, "automatica")
        self.assertEqual(a.carroceria, "sedan")
        self.assertEqual(a.estado_titulo, "limpio")
        self.assertEqual(a.vendedor, "particular")
        self.assertEqual(a.dias_publicado, max(0, (date.today() - date(2026, 12, 20)).days))
        self.assertEqual(a.texto, CRAIGSLIST_EN)
        self.assertFalse(a.es_subasta)

    def test_2_facebook_ingles(self):
        a = manual.desde_texto(FACEBOOK_EN, "https://www.facebook.com/marketplace/item/1234567890123456/?ref=search")
        self.assertEqual(a.fuente, "facebook")
        self.assertEqual(a.id_fuente, "1234567890123456")
        self.assertEqual(a.precio, 1800)
        self.assertEqual((a.anio, a.marca, a.modelo, a.version), (2004, "Toyota", "Corolla", "CE"))
        self.assertEqual(a.millaje, 212000)
        self.assertEqual(a.transmision, "manual")
        self.assertEqual(a.dias_publicado, 21)
        self.assertEqual(a.estado_titulo, "limpio")

    def test_3_offerup_espanol(self):
        a = manual.desde_texto(OFFERUP_ES, "https://offerup.com/item/detail/abc123-def456")
        self.assertEqual(a.fuente, "offerup")
        self.assertEqual(a.id_fuente, "abc123-def456")
        self.assertEqual(a.precio, 2000)
        self.assertEqual((a.anio, a.marca, a.modelo, a.version), (2003, "Honda", "Accord", "EX"))
        self.assertEqual(a.millaje, 165000)
        self.assertIsNone(a.transmision)  # "la transmisión patina" no dice cuál es
        self.assertEqual(a.carroceria, "sedan")
        self.assertEqual(a.zip, "77002")
        self.assertEqual(a.estado_titulo, "limpio")
        self.assertEqual(a.vendedor, "particular")

    def test_4_craigslist_espanol_sin_link(self):
        a = manual.desde_texto(CRAIGSLIST_ES)
        self.assertEqual(a.fuente, "manual")
        self.assertIsNone(a.url)
        self.assertEqual(a.precio, 1500)
        self.assertEqual((a.anio, a.marca, a.modelo), (2006, "Nissan", "Sentra"))
        self.assertEqual(a.millaje, 178000)
        self.assertEqual(a.transmision, "manual")
        self.assertEqual(a.estado_titulo, "limpio")
        # mismo texto -> mismo id (sirve para no duplicar)
        self.assertEqual(a.id_fuente, manual.desde_texto("  " + CRAIGSLIST_ES + "\n").id_fuente)

    def test_5_salvage_con_deposito(self):
        a = manual.desde_texto(ESTAFA_SALVAGE)
        self.assertEqual(a.precio, 900)  # no el depósito de $200
        self.assertEqual((a.anio, a.marca, a.modelo, a.version), (2012, "Chevrolet", "Cruze", "LT"))
        self.assertEqual(a.millaje, 98000)
        self.assertEqual(a.transmision, "automatica")
        self.assertEqual(a.estado_titulo, "salvage")
        self.assertEqual(a.carroceria, "sedan")

    def test_6_vin_y_precio_en_k(self):
        vin = vin_con_digito("JM1BK343081000005")
        texto = f"""2008 Mazda 3 hatchback 5 speed
2.5k obo
VIN: {vin}
mileage 145k, timing chain fine, needs clutch soon. Rebuilt transmission last year. Clean title. Zip code 77084"""
        a = manual.desde_texto(texto)
        self.assertEqual(a.vin, vin)
        self.assertTrue(a.datos_extra["vin_digito_ok"])
        self.assertEqual(a.precio, 2500)
        self.assertEqual((a.anio, a.marca, a.modelo), (2008, "Mazda", "Mazda3"))
        self.assertEqual(a.carroceria, "hatchback")
        self.assertEqual(a.transmision, "manual")
        self.assertEqual(a.millaje, 145000)
        self.assertEqual(a.zip, "77084")
        self.assertEqual(a.estado_titulo, "limpio")  # "rebuilt transmission" no es título rebuilt

    def test_7_facebook_espanol(self):
        a = manual.desde_texto(FACEBOOK_ES, "https://m.facebook.com/marketplace/item/998877665544/")
        self.assertEqual(a.fuente, "facebook")
        self.assertEqual(a.precio, 2200)
        self.assertEqual((a.anio, a.marca, a.modelo, a.version), (2011, "Ford", "Focus", "SE"))
        self.assertEqual(a.millaje, 130000)
        self.assertEqual(a.transmision, "automatica")
        self.assertEqual(a.dias_publicado, 2)
        self.assertEqual(a.estado_titulo, "limpio")
        self.assertEqual(a.distancia_millas, 8.0)

    def test_8_offerup_rebuilt(self):
        a = manual.desde_texto(OFFERUP_EN_REBUILT, "https://offerup.com/item/detail/1a2b3c4d")
        self.assertEqual(a.precio, 2400)
        self.assertEqual((a.anio, a.marca, a.modelo, a.version), (2009, "Honda", "Fit", "Sport"))
        self.assertEqual(a.carroceria, "hatchback")
        self.assertEqual(a.millaje, 156000)
        self.assertEqual(a.transmision, "automatica")
        self.assertEqual(a.estado_titulo, "rebuilt")

    def test_9_solo_link(self):
        url = "https://houston.craigslist.org/ctd/d/houston-2010-toyota-camry-le/7809999999.html"
        a = manual.desde_texto("", url)
        self.assertEqual(a.fuente, "craigslist")
        self.assertEqual(a.vendedor, "dealer")
        self.assertEqual((a.anio, a.marca, a.modelo, a.version), (2010, "Toyota", "Camry", "LE"))
        self.assertIsNone(a.precio)
        self.assertIn("no encontré el precio en el texto", a.datos_extra["advertencias"])

    def test_10_vacio_da_error(self):
        with self.assertRaises(ValueError):
            manual.desde_texto("   ", None)

    def test_11_vin_mal_copiado(self):
        vin = vin_con_digito("1HGCM82633A004352")
        malo = vin[:8] + ("0" if vin[8] != "0" else "1") + vin[9:]
        a = manual.desde_texto(f"2003 Honda Accord $1,900 VIN {malo}")
        self.assertEqual(a.vin, malo)
        self.assertFalse(a.datos_extra["vin_digito_ok"])
        self.assertTrue(any("VIN" in x for x in a.datos_extra["advertencias"]))

    def test_12_fuente_otro_y_fotos(self):
        a = manual.desde_texto("2005 Toyota Camry LE $2,000 https://fotos.example/camry1.jpg", "https://www.ejemplo.com/aviso/1")
        self.assertEqual(a.fuente, "otro")
        self.assertEqual(a.fotos, ["https://fotos.example/camry1.jpg"])


class TestExtractores(unittest.TestCase):
    def test_precios(self):
        casos = {"$2,300": 2300, "$2300 obo": 2300, "$2.3k": 2300, "2.5k obo": 2500, "asking 1800": 1800,
                 "precio: 2,100": 2100, "Pido 1900 dólares": 1900, "$2,500 or best offer": 2500,
                 "120k miles, $3k firm": 3000, "only 98k miles": None, "new tires $400 asking $1,700": 1700,
                 # M3 de GLaDOS
                 "OBO 1800": 1800, "1800$": 1800, "2006 Honda Civic 1800$ obo": 1800,
                 "selling for 1500 dollars": 1500, "2006 Honda Civic\nselling for 1500 dollars": 1500,
                 "2006 Honda Civic $1": 1, "$0 (call for price)": None, "Price: $ 2 300": 2300,
                 "precio: 2 mil": 2000, "cash 2200 or trade": 2200, "$1500 or $1200 if today": 1500,
                 "$1.800": 1800, "$50 deposit to hold, asking $1,900": 1900, "200k+ miles obo": None}
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(T.extraer_precio(texto), esperado)

    def test_millaje(self):
        casos = {"120k miles": 120000, "120,000 mi": 120000, "145 mil millas": 145000,
                 "Mileage: 98,500": 98500, "odometer: 189000": 189000, "15 miles away, 160k miles": 160000,
                 "millaje 175000": 175000, "sin dato": None,
                 # M4 de GLaDOS
                 "200k+ miles": 200000, "2005 civic 99k": 99000, "2006 Honda Civic 99k miles": 99000,
                 "miles: unknown": None, "1,200,000 miles": None, "2.5k obo": None, "asking 25k": None,
                 "$30k car for 2k": None}
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(T.extraer_millaje(texto), esperado)

    def test_transmision(self):
        casos = {"5 speed manual": "manual", "stick shift": "manual", "es estándar": "manual",
                 "automatic, cold ac": "automatica", "4-speed automatic": "automatica", "CVT": "automatica",
                 "manual windows, automatic": "automatica", "owner's manual included": None,
                 "transmisión automática": "automatica", "nada": None}
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(T.extraer_transmision(texto), esperado)

    def test_titulo(self):
        casos = {"clean title": "limpio", "not salvage, clean title": "limpio", "salvage title": "salvage",
                 "rebuilt engine, clean title": "limpio", "bonded title": "bonded", "sin título": "sin_titulo",
                 "lost title": "sin_titulo", "título reconstruido": "rebuilt", "": None}
        for texto, esperado in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(T.extraer_estado_titulo(texto), esperado)

    def test_modelo_sin_marca_y_alias(self):
        self.assertEqual(T.extraer_marca_modelo("2006 corolla for sale")[:2], ("Toyota", "Corolla"))
        self.assertEqual(T.extraer_marca_modelo("chevy cobalt ss")[:2], ("Chevrolet", "Cobalt"))
        self.assertEqual(T.extraer_marca_modelo("Lexus es300 2002")[:2], ("Lexus", "ES"))
        self.assertEqual(T.extraer_marca_modelo("se vende mini van")[:2], (None, None))

    def test_fuente_desde_url(self):
        self.assertEqual(manual.fuente_desde_url("https://houston.craigslist.org/cto/d/x/1.html"), "craigslist")
        self.assertEqual(manual.fuente_desde_url("offerup.com/item/detail/1"), "offerup")
        self.assertEqual(manual.fuente_desde_url("https://fb.me/abc"), "facebook")
        self.assertEqual(manual.fuente_desde_url(None), "manual")



class TestSubastasManuales(unittest.TestCase):
    """G6 de GLaDOS: un enlace de Copart o IAAI pegado a mano tiene que ser subasta (para cobrar sus tarifas)."""

    def test_copart(self):
        a = manual.desde_texto("COPART Lot 12345678 2007 Mazda 3 hatchback, current bid $1,000, run and drive, "
                               "clean title", "https://www.copart.com/lot/12345678")
        self.assertEqual((a.fuente, a.es_subasta, a.datos_extra["tipo_subasta"]), ("copart", True, "copart"))
        self.assertEqual(a.precio, 1000)

    def test_iaai(self):
        a = manual.desde_texto("IAA auction 2008 Toyota Corolla CE sedan, buy now $1,800, starts and drives",
                               "https://www.iaai.com/VehicleDetail/123")
        self.assertEqual((a.fuente, a.es_subasta, a.datos_extra["tipo_subasta"]), ("iaai", True, "iaai"))

    def test_gobierno(self):
        for url in ("https://www.govdeals.com/asset/123/4567", "https://www.publicsurplus.com/sms/auction/view?auc=1",
                    "https://gsaauctions.gov/auctions/preview/1"):
            with self.subTest(url=url):
                a = manual.desde_texto("2009 Ford Focus SE sedan, current bid $900", url)
                self.assertEqual((a.fuente, a.es_subasta, a.datos_extra["tipo_subasta"]), ("gobierno", True, "gobierno"))

    def test_texto_sin_enlace(self):
        a = manual.desde_texto("Copart lot 2007 Honda Civic, bid $1,200, run and drive")
        self.assertEqual((a.fuente, a.es_subasta, a.datos_extra["tipo_subasta"]), ("manual", True, "copart"))

    def test_craigslist_que_nombra_copart_no_es_subasta(self):
        a = manual.desde_texto("2007 Honda Civic $2,000, bought at copart last year, clean title now",
                               "https://houston.craigslist.org/cto/d/x/7801234500.html")
        self.assertEqual(a.fuente, "craigslist")
        self.assertFalse(a.es_subasta)
        self.assertNotIn("tipo_subasta", a.datos_extra)

    def test_anuncio_normal_no_es_subasta(self):
        a = manual.desde_texto(CRAIGSLIST_ES)
        self.assertFalse(a.es_subasta)


class TestNombreVehiculo(unittest.TestCase):
    """M11 de GLaDOS: 'Mazda Mazda3' repetía la marca."""

    def test_no_repite_la_marca(self):
        self.assertEqual(T.nombre_vehiculo(2006, "Mazda", "Mazda3"), "2006 Mazda3")
        self.assertEqual(T.nombre_vehiculo(2006, "Honda", "Civic", "LX"), "2006 Honda Civic LX")
        self.assertEqual(T.nombre_vehiculo(None, "Toyota", None), "Toyota")


if __name__ == "__main__":
    unittest.main()
