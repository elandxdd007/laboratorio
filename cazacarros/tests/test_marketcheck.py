"""Pruebas de cazacarros.fuentes.marketcheck — sin red, con una respuesta de ejemplo armada según la doc oficial."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apoyo_fuentes import CONFIG, RedFalsa, asegurar_modelos, fixture  # noqa: E402

asegurar_modelos()
from cazacarros.fuentes import _red, marketcheck  # noqa: E402

CLAVE = "clave-secreta-de-prueba-123"
SECRETOS = {"MARKETCHECK_API_KEY": CLAVE}


class TestMarketcheck(unittest.TestCase):
    def tearDown(self):
        marketcheck.terminar_sesion()  # la caché de una búsqueda no pasa a otra prueba

    def test_sin_clave_no_disponible_y_no_busca(self):
        f = marketcheck.Marketcheck()
        self.assertEqual(f.disponible({}), (False, "falta MARKETCHECK_API_KEY"))
        with RedFalsa({}) as red:
            self.assertEqual(f.buscar(CONFIG, {}), [])
        self.assertEqual(red.pedidos, [])

    def test_buscar_mapea_anuncios(self):
        with RedFalsa({"api.marketcheck.com/v2/search/car/active": fixture("marketcheck_ejemplo.json")}) as red:
            anuncios = marketcheck.Marketcheck().buscar(CONFIG, SECRETOS)
        self.assertEqual(len(anuncios), 3)
        civic = anuncios[0]
        self.assertEqual(civic.fuente, "marketcheck")
        self.assertEqual(civic.id_fuente, "1HGES16575L000001-abc123")
        self.assertEqual((civic.anio, civic.marca, civic.modelo, civic.version), (2005, "Honda", "Civic", "LX"))
        self.assertEqual(civic.precio, 2300.0)
        self.assertEqual(civic.millaje, 168000)
        self.assertEqual(civic.transmision, "automatica")
        self.assertEqual(civic.carroceria, "sedan")
        self.assertEqual(civic.vin, "1HGES16575L000001")
        self.assertEqual(civic.zip, "77002")
        self.assertEqual(civic.distancia_millas, 6.4)
        self.assertEqual(civic.dias_publicado, 38)
        self.assertEqual(civic.vendedor, "dealer")
        self.assertEqual(civic.estado_titulo, "limpio")
        self.assertEqual(len(civic.fotos), 2)
        self.assertFalse(civic.es_subasta)
        self.assertEqual(civic.url, "https://autoshouston.example/inventario/2005-honda-civic")

        altima = anuncios[1]
        self.assertEqual(altima.marca, "Nissan")
        self.assertEqual(altima.transmision, "manual")
        self.assertIsNone(altima.estado_titulo)  # carfax_clean_title false no prueba que sea salvage

        cavalier = anuncios[2]
        self.assertEqual(cavalier.vendedor, "particular")
        self.assertEqual(cavalier.carroceria, "cupe")
        self.assertEqual(cavalier.transmision, "manual")
        self.assertEqual(cavalier.zip, "77429")
        self.assertEqual(cavalier.dias_publicado, 12)

        self.assertEqual(len(red.pedidos), 1)  # num_found=3 < 50: una sola página
        url = red.urls()[0]
        for esperado in ("car_type=used", "zip=77001", "radius=50", "price_range=0-2500",
                         "body_type=Sedan,Coupe,Hatchback", "rows=50", "start=0"):
            self.assertIn(esperado, url)
        self.assertEqual(red.pedidos[0].get_header("User-agent"), "cazacarros/0.1 (uso personal)")

    def test_paginacion(self):
        pagina = {"num_found": 120, "listings": [dict(fixture("marketcheck_ejemplo.json")["listings"][0], id=f"id{i}")
                                                  for i in range(50)]}
        pagina2 = {"num_found": 120, "listings": [dict(fixture("marketcheck_ejemplo.json")["listings"][1], id=f"x{i}")
                                                   for i in range(50)]}
        with RedFalsa({"SEQ:/search/car/active": [pagina, pagina2]}) as red:
            anuncios = marketcheck.Marketcheck().buscar(dict(CONFIG, marketcheck_paginas=2), SECRETOS)
        self.assertEqual(len(anuncios), 100)
        self.assertIn("start=50", red.urls()[1])

    def test_particulares_opcional(self):
        with RedFalsa({"/search/car/active": {"listings": []},
                       "/search/car/fsbo/active": fixture("marketcheck_ejemplo.json")}) as red:
            anuncios = marketcheck.Marketcheck().buscar(dict(CONFIG, marketcheck_particulares=True), SECRETOS)
        self.assertEqual(len(anuncios), 3)
        self.assertTrue(any("/fsbo/" in u for u in red.urls()))

    def test_error_no_muestra_la_clave(self):
        with RedFalsa({"marketcheck.com": 401}):
            with self.assertRaises(_red.ErrorFuente) as ctx:
                _red.pedir_json(marketcheck.URL_BASE + marketcheck.RUTA_DEALERS,
                                params=marketcheck.parametros_busqueda(CONFIG, CLAVE), secretos=[CLAVE])
            self.assertNotIn(CLAVE, str(ctx.exception))
            with self.assertLogs("cazacarros.fuentes.marketcheck", level="WARNING") as logs:
                self.assertEqual(marketcheck.Marketcheck().buscar(CONFIG, SECRETOS), [])
        self.assertFalse(any(CLAVE in linea for linea in logs.output))

    def test_ocultar(self):
        txt = _red.ocultar(f"https://x/y?api_key={CLAVE}&zip=77001", [CLAVE])
        self.assertNotIn(CLAVE, txt)
        self.assertIn("zip=77001", txt)


if __name__ == "__main__":
    unittest.main()
