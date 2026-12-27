import unittest

from cazacarros.evaluar import evaluar
from cazacarros.explicacion import checklist, explicar, oferta, techo
from tests.ayuda_nucleo import COMPARABLES, anuncio, config_prueba, fixtures

CFG = config_prueba()


def ev_de(a, comp=None):
    return evaluar(a, CFG, {}, enriquecer=False, comparables=comp if comp is not None else COMPARABLES["Civic"])


class TestExplicacion(unittest.TestCase):
    def test_buena_oportunidad(self):
        fx = fixtures()
        a = fx["bueno-civic"]
        ev = ev_de(a)
        lineas = ev.explicacion.split("\n")
        self.assertIn(len(lineas), (3, 4))
        self.assertTrue(lineas[0].startswith("SÍ"), lineas[0])
        self.assertIn("Civic", lineas[0])
        self.assertIn("Revisar en persona", ev.explicacion)
        self.assertIn("Ofrecer $", ev.explicacion)
        self.assertIn("pastillas de freno", ev.explicacion)

    def test_descartado(self):
        ev = ev_de(fixtures()["flood-corolla"], COMPARABLES["Corolla"])
        lineas = ev.explicacion.split("\n")
        self.assertIn(len(lineas), (3, 4))
        self.assertTrue(lineas[0].startswith("NO:"))
        self.assertIn("inundación", lineas[0].lower())
        self.assertEqual(ev.oferta_sugerida, 0)

    def test_ganancia_baja(self):
        a = anuncio("runs and drives", titulo="2008 Toyota Corolla", precio=2400.0)
        ev = ev_de(a, [3000, 3100, 3200])
        self.assertTrue(ev.explicacion.startswith("NO conviene"), ev.explicacion)
        self.assertIn("mínimo", ev.explicacion)

    def test_sin_comparables(self):
        ev = ev_de(anuncio("runs and drives", titulo="2008 Toyota Corolla"), [])
        self.assertTrue(ev.explicacion.startswith("DUDOSO"), ev.explicacion)
        self.assertIn(len(ev.explicacion.split("\n")), (3, 4))


class TestChecklist(unittest.TestCase):
    def test_items_obligatorios(self):
        a = fixtures()["bueno-civic"]
        items = " ".join(checklist(a, ev_de(a))).lower()
        for palabra in ("inundación", "humedad", "óxido", "barro", "fugas", "luces del tablero", "a/c", "título",
                        "vin", "nombre del vendedor"):
            self.assertIn(palabra, items, palabra)

    def test_items_especificos(self):
        a = fixtures()["bueno-civic"]
        items = " ".join(checklist(a, ev_de(a)))
        self.assertIn("Embrague", items)              # es manual
        self.assertIn("pastillas de freno", items)    # falla detectada
        sin_vin = anuncio("doesn't start", titulo="2008 Toyota Corolla")
        items = " ".join(checklist(sin_vin, ev_de(sin_vin)))
        self.assertIn("Pedir el VIN", items)
        self.assertIn("grúa", items)


class TestOferta(unittest.TestCase):
    def test_oferta_razonable(self):
        a = anuncio("runs and drives", titulo="2008 Toyota Corolla", precio=2000.0)
        ev = ev_de(a, COMPARABLES["Corolla"])
        o = oferta(a, ev, CFG)
        self.assertEqual(o % 50, 0)
        self.assertLessEqual(o, 2000 * 0.85)
        self.assertLessEqual(o, techo(a, ev, CFG))
        self.assertGreater(o, 0)

    def test_sin_precio_oferta_cero(self):
        a = anuncio("runs and drives", titulo="2008 Toyota Corolla", precio=None)
        ev = ev_de(a, COMPARABLES["Corolla"])
        self.assertEqual(oferta(a, ev, CFG), 0.0)
        texto = explicar(a, ev, CFG)
        self.assertTrue(texto.startswith("DUDOSO"), texto)
        self.assertIn("Pedí el precio", texto)

    def test_motivado_ofrece_menos(self):
        a1 = anuncio("runs and drives", titulo="2008 Toyota Corolla", precio=2000.0)
        a2 = anuncio("runs and drives, must sell, OBO", titulo="2008 Toyota Corolla", precio=2000.0)
        self.assertLess(oferta(a2, ev_de(a2, COMPARABLES["Corolla"]), CFG),
                        oferta(a1, ev_de(a1, COMPARABLES["Corolla"]), CFG))

    def test_techo_limita(self):
        a = anuncio("runs and drives", titulo="2008 Toyota Corolla", precio=2400.0)
        ev = ev_de(a, [3600, 3700, 3800])
        self.assertLessEqual(oferta(a, ev, CFG), max(techo(a, ev, CFG), 0))

    def test_subasta_es_puja_maxima(self):
        a = anuncio("runs and drives", titulo="2008 Toyota Corolla", precio=1200.0, es_subasta=True)
        ev = ev_de(a, COMPARABLES["Corolla"])
        t = techo(a, ev, CFG)
        self.assertEqual(oferta(a, ev, CFG), t - t % 50)
        self.assertIn("Pujar", explicar(a, ev, CFG))


if __name__ == "__main__":
    unittest.main()
