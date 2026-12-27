import unittest

from cazacarros.reglas import descartes, senales
from tests.ayuda_nucleo import anuncio, config_prueba

CFG = config_prueba()


def motivos(texto, titulo="2008 Honda Civic LX", cfg=CFG, valor=None, **kw):
    return descartes(anuncio(texto, titulo=titulo, **kw), cfg, valor_mercado=valor)


def descarta(texto, contiene, **kw):
    m = motivos(texto, **kw)
    return any(contiene.lower() in x.lower() for x in m), m


class TestDescartesTitulo(unittest.TestCase):
    def test_salvage_rebuilt_bonded_sin_titulo(self):
        for texto, esperado in [("Salvage title, runs good", "salvage"), ("rebuilt title", "rebuilt"),
                                ("título reconstruido", "rebuilt"), ("bonded title only", "bonded"),
                                ("no title, bill of sale only", "sin título"), ("perdí el título, sin titulo", "sin título"),
                                ("lost title", "sin título")]:
            ok, m = descarta(texto, esperado)
            self.assertTrue(ok, f"{texto!r} -> {m}")

    def test_estado_titulo_de_la_fuente(self):
        ok, _ = descarta("runs great", "salvage", estado_titulo="salvage")
        self.assertTrue(ok)

    def test_no_falsos_positivos_de_titulo(self):
        for texto in ["Clean title, rebuilt engine 20k miles ago", "clean title, never salvage", "no title issues",
                      "rebuilt transmission last year, clean blue title", "not a salvage, clean title"]:
            self.assertEqual(motivos(texto), [], texto)


class TestDescartesAgua(unittest.TestCase):
    def test_inundacion(self):
        for texto in ["flood car, runs", "Water damage on the floor", "Hurricane Harvey car", "se inundó en Harvey",
                      "carro inundado", "le entró agua al carro", "water got inside the cabin", "has some water in the trunk",
                      "flooded during Beryl"]:
            ok, m = descarta(texto, "agua")
            self.assertTrue(ok, f"{texto!r} -> {m}")

    def test_no_falsos_positivos_agua(self):
        for texto in ["Water pump leaking a little", "needs water pump", "no flood", "never been in a flood",
                      "flood free", "no water damage", "radiator leaking water, needs radiator",
                      "bomba de agua gotea", "temperatura del agua sube un poco", "not flooded, never flood",
                      "comes with flood lights", "no flood or water damage"]:
            self.assertFalse(any("agua" in x.lower() for x in motivos(texto)), texto)


class TestDescartesDanos(unittest.TestCase):
    def test_estructural(self):
        for texto in ["frame damage on the rear", "bent frame", "daño estructural", "chasis doblado"]:
            ok, m = descarta(texto, "estructural")
            self.assertTrue(ok, f"{texto!r} -> {m}")
        self.assertEqual(motivos("no frame damage, clean"), [])

    def test_airbags(self):
        for texto in ["airbags deployed", "both air bags went off", "bolsas de aire desplegadas", "deployed airbag"]:
            ok, m = descarta(texto, "airbag")
            self.assertTrue(ok, f"{texto!r} -> {m}")
        self.assertEqual(motivos("airbags not deployed, light fender bender"), [])
        self.assertEqual(motivos("no deployed airbags"), [])

    def test_motor(self):
        for texto in ["blown engine", "engine is seized", "rod knock", "needs a new engine", "motor desbielado",
                      "threw a rod", "low compression"]:
            ok, m = descarta(texto, "motor")
            self.assertTrue(ok, f"{texto!r} -> {m}")
        for texto in ["bad engine mount", "engine runs strong", "rebuilt engine 20k ago", "no engine problems",
                      "check engine light on"]:
            self.assertFalse(any("motor" in x.lower() for x in motivos(texto)), texto)

    def test_transmision(self):
        for texto in ["transmission slipping", "bad transmission", "no reverse", "needs a transmission",
                      "transmisión patina", "won't go into gear"]:
            ok, m = descarta(texto, "transmisión")
            self.assertTrue(ok, f"{texto!r} -> {m}")
        for texto in ["clutch slipping a little", "transmission shifts smooth", "no transmission problems",
                      "rebuilt transmission last year"]:
            self.assertFalse(any("transmisión" in x.lower() for x in motivos(texto)), texto)

    def test_motor_transmision_activable(self):
        cfg = config_prueba(descartar_motor_transmision=False)
        self.assertEqual(motivos("transmission slipping, blown engine", cfg=cfg), [])


class TestDescartesVendedor(unittest.TestCase):
    def test_no_es_dueno(self):
        for texto in ["title not in my name", "open title", "jumped title", "title is in my cousin's name",
                      "no está a mi nombre", "título abierto", "never put it in my name",
                      "Selling for my uncle, title in his name.", "selling my cousin's car", "selling it for a friend",
                      "title is in her name", "the car belongs to my brother", "vendo el carro de mi primo",
                      "es de mi hermano, él firma"]:
            ok, m = descarta(texto, "dueño")
            self.assertTrue(ok, f"{texto!r} -> {m}")
        self.assertEqual(motivos("clean title in my name"), [])

    def test_conyuge_es_riesgo_no_descarte(self):
        a = anuncio("title is in my wife's name, she will sign")
        self.assertEqual(descartes(a, CFG), [])
        self.assertTrue(any("cónyuge" in r for r in senales(a, CFG)[1]))

    def test_estafa_texto(self):
        for texto in ["send a deposit to hold it", "shipping only", "I can't show the car", "pay with gift cards",
                      "I am deployed overseas", "zelle first then I ship", "mándame un depósito",
                      "my shipping company will deliver"]:
            ok, m = descarta(texto, "estafa")
            self.assertTrue(ok, f"{texto!r} -> {m}")
        for texto in ["no deposit needed, cash only", "carbon deposits cleaned", "depósito de refrigerante roto"]:
            self.assertFalse(any("estafa" in x.lower() for x in motivos(texto)), texto)

    def test_precio_absurdo_y_relleno(self):
        ok, m = descarta("runs great", "absurdo", precio=900, valor=9000)
        self.assertTrue(ok, m)
        ok, m = descarta("runs great", "no creíble", precio=1)
        self.assertTrue(ok, m)
        self.assertEqual(motivos("runs great", precio=1500, valor=4000), [])


class TestDescartesFiltros(unittest.TestCase):
    def test_carroceria(self):
        for titulo, nombre in [("2004 Ford Ranger", "pickup"), ("2008 Honda CR-V", "SUV"), ("2007 Toyota Sienna", "van")]:
            ok, m = descarta("runs", nombre, titulo=titulo)
            self.assertTrue(ok, f"{titulo} -> {m}")
        self.assertEqual(motivos("runs", titulo="carro barato"), [])   # desconocida: no descarta (es riesgo)

    def test_precio_y_radio(self):
        self.assertTrue(descarta("x", "máximo", precio=2600)[0])
        self.assertEqual(motivos("x", precio=2500), [])
        self.assertTrue(descarta("x", "radio", distancia_millas=51)[0])
        self.assertEqual(motivos("x", distancia_millas=None), [])


class TestSinCitas(unittest.TestCase):
    def test_descartes_y_senales_sin_citas(self):
        a = anuncio("flood car zzunico, doesn't start, some rust zzotro")
        con = descartes(a, CFG)
        sin = descartes(a, CFG, citar=False)
        self.assertIn("«", con[0])
        self.assertEqual(sin, ["Inundación o mención de agua"])
        riesgo = " ".join(senales(a, CFG, citar=False)[1])
        self.assertNotIn("«", riesgo)
        self.assertNotIn("zzotro", riesgo)
        self.assertIn("No arranca o no se puede manejar (ir con batería", riesgo)
        self.assertIn("Golpes, óxido o pintura dañada", riesgo)


class TestSenales(unittest.TestCase):
    def pos(self, texto, **kw):
        return " | ".join(senales(anuncio(texto, **kw), CFG)[0])

    def riesgo(self, texto, **kw):
        return " | ".join(senales(anuncio(texto, **kw), CFG)[1])

    def test_funciona(self):
        self.assertIn("Funciona", self.pos("runs and drives"))
        self.assertIn("Funciona", self.pos("anda bien, lo manejo diario"))
        self.assertIn("Funciona", self.pos("motor y transmisión al 100"))
        self.assertNotIn("Funciona", self.pos("doesn't run, runs and drives when it had a battery"))
        self.assertIn("No arranca", self.riesgo("does not start"))

    def test_carroceria_sana(self):
        self.assertIn("Carrocería y pintura sanas", self.pos("No rust, clean body, good paint"))
        self.assertIn("Carrocería y pintura sanas", self.pos("sin golpes ni óxido"))
        self.assertNotIn("Golpes", self.riesgo("rust free, no dents"))
        self.assertIn("Golpes", self.riesgo("some rust on the quarter panel and a dent"))

    def test_interior_sucio_y_fotos(self):
        self.assertIn("Interior sucio", self.pos("Interior is dirty, smoker, needs a detail"))
        self.assertIn("Interior sucio", self.pos("está sucio por dentro, necesita limpieza"))
        self.assertNotIn("Interior sucio", self.pos("interior not dirty at all"))
        self.assertIn("Sin fotos", self.pos("x", fotos=[]))
        self.assertIn("Pocas fotos", self.pos("x", fotos=["a"]))
        self.assertIn("Fotos malas", self.pos("pics don't do it justice"))

    def test_falla_barata(self):
        p = self.pos("water pump leaking")
        self.assertIn("Falla barata", p)
        self.assertIn("bomba de agua", p)
        self.assertNotIn("Falla barata", self.pos("new battery, new tires"))

    def test_titulo_limpio_a_nombre(self):
        self.assertIn("Título limpio a nombre del vendedor", self.pos("clean title in my name"))
        self.assertIn("Título limpio a nombre del vendedor", self.pos("título limpio a mi nombre"))
        self.assertIn("Título limpio a nombre del vendedor", self.pos("título azul a mi nombre"))
        self.assertIn("confirmar que esté a nombre", self.pos("clean title"))

    def test_modelo_facil_y_manual(self):
        p = self.pos("5 speed manual", titulo="2007 Toyota Corolla CE")
        self.assertIn("Modelo fácil", p)
        self.assertIn("Transmisión manual", p)
        self.assertNotIn("Modelo fácil", self.pos("x", titulo="2007 BMW 328i"))

    def test_motivado(self):
        for texto in ["must sell, moving", "OBO", "need it gone this week", "me mudo, acepto ofertas", "price reduced"]:
            self.assertIn("Vendedor motivado", self.pos(texto), texto)
        self.assertIn("publicado hace 45 días", self.pos("x", dias_publicado=45))
        self.assertIn("bajó de $2,200", self.pos("x", precio=1900.0, datos_extra={"precio_anterior": 2200}))
        self.assertNotIn("Vendedor motivado", self.pos("price is firm, not negotiable"))

    def test_riesgos_varios(self):
        self.assertIn("humedad", self.riesgo("smells musty inside"))
        self.assertIn("dealer", self.riesgo("x", vendedor="dealer"))
        self.assertIn("Millaje alto", self.riesgo("x", millaje=250000))
        self.assertIn("Subasta", self.riesgo("x", es_subasta=True))
        self.assertIn("Sin VIN", self.riesgo("x"))
        self.assertNotIn("Sin VIN", self.riesgo("x", vin="1HGCM82633A004352"))
        self.assertIn("Millaje no real", self.riesgo("TMU, odometer broken"))
        self.assertIn("prueba de manejo", self.riesgo("no test drives"))
        self.assertIn("Falla grave", self.riesgo("timing chain rattling"))


if __name__ == "__main__":
    unittest.main()
