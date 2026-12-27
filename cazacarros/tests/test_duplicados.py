import unittest

from cazacarros.duplicados import deduplicar
from tests.ayuda_nucleo import anuncio, fixtures


class TestDuplicados(unittest.TestCase):
    def test_mismo_vin(self):
        a = anuncio(id_fuente="a", vin="1HGCM82633A004352", fotos=[])
        b = anuncio(id_fuente="b", vin="1hgcm82633a004352", titulo="otro titulo", precio=2400, fotos=["x"] * 9)
        r = deduplicar([a, b])
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0].id_fuente, "b")            # el más completo
        self.assertEqual(r[0].datos_extra["duplicados"], ["prueba:a"])

    def test_sin_vin_parecidos(self):
        a = anuncio(id_fuente="a", titulo="2007 Honda Civic", millaje=168000, precio=1800)
        b = anuncio(id_fuente="b", titulo="Civic 2007 manual", millaje=168500, precio=1750)
        r = deduplicar([a, b])
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0].datos_extra.get("precio_mas_bajo_visto"), 1750)

    def test_distintos_no_se_juntan(self):
        a = anuncio(id_fuente="a", titulo="2007 Honda Civic", millaje=168000, precio=1800)
        b = anuncio(id_fuente="b", titulo="2007 Honda Civic", millaje=120000, precio=1800)
        c = anuncio(id_fuente="c", titulo="2008 Honda Civic", millaje=168000, precio=1800)
        d = anuncio(id_fuente="d", vin="1HGCM82633A004352", titulo="2007 Honda Civic", millaje=168000)
        e = anuncio(id_fuente="e", vin="2HGFA16557H000001", titulo="2007 Honda Civic", millaje=168000)
        self.assertEqual(len(deduplicar([a, b, c])), 3)
        self.assertEqual(len(deduplicar([d, e])), 2)

    def test_fixtures(self):
        fx = fixtures()
        r = deduplicar(list(fx.values()))
        self.assertEqual(len(r), len(fx) - 1)          # el Civic aparece dos veces
        civic = [a for a in r if a.id_fuente in ("bueno-civic", "duplicado-civic")]
        self.assertEqual(len(civic), 1)
        self.assertEqual(civic[0].id_fuente, "bueno-civic")


if __name__ == "__main__":
    unittest.main()
