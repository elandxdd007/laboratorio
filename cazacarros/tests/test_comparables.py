"""Pruebas de cazacarros.fuentes.comparables — sin red; la base local se simula con un objeto falso."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apoyo_fuentes import CONFIG, RedFalsa, asegurar_modelos, fixture  # noqa: E402

asegurar_modelos()
from cazacarros.fuentes import comparables as C  # noqa: E402
from cazacarros.fuentes import manual, marketcheck  # noqa: E402

SECRETOS = {"MARKETCHECK_API_KEY": "clave-de-prueba-xyz"}


def civic():
    return manual.desde_texto("2005 Honda Civic LX $1,900 170k miles automatic clean title")


class BaseFalsa:
    def __init__(self, filas, firma_vieja=False):
        self.filas = filas
        self.firma_vieja = firma_vieja
        self.llamadas = 0

    def listar(self, *args, **kw):
        self.llamadas += 1
        self.ultimos_kw = kw
        if self.firma_vieja and (args or kw):
            raise TypeError("listar() no acepta argumentos")
        return self.filas


class TestComparables(unittest.TestCase):
    def setUp(self):
        marketcheck.terminar_sesion()  # cada prueba empieza sin caché

    def tearDown(self):
        marketcheck.terminar_sesion()

    def test_con_marketcheck(self):
        datos = fixture("marketcheck_ejemplo.json")
        datos["listings"].append({"id": "barato", "vin": "X", "price": 100, "build": {}})  # precio trampa
        with RedFalsa({"api.marketcheck.com/v2/search/car/active": datos}) as red:
            precios = C.comparables(civic(), CONFIG, SECRETOS)
        self.assertEqual(precios, [2300.0, 1950.0, 1500.0])
        url = red.urls()[0]
        for esperado in ("make=Honda", "model=Civic", "year_range=2003-2007", "zip=77001", "car_type=used"):
            self.assertIn(esperado, url)
        self.assertNotIn("price_range", url)  # para el valor de reventa no se limita el precio
        self.assertNotIn("miles_range", url)  # el millaje se filtra en memoria: así 1 llamada sirve a todo el grupo

    def test_excluye_el_mismo_vin(self):
        a = civic()
        a.vin = "1HGES16575L000001"
        with RedFalsa({"marketcheck.com": fixture("marketcheck_ejemplo.json")}):
            precios = C.comparables(a, CONFIG, SECRETOS)
        self.assertEqual(precios, [1950.0, 1500.0])

    def test_sin_clave_usa_la_base(self):
        filas = [
            {"fuente": "manual", "id_fuente": "a", "marca": "Honda", "modelo": "Civic", "anio": 2004, "millaje": 150000, "precio": 2800},
            {"fuente": "manual", "id_fuente": "b", "marca": "Honda", "modelo": "Civic", "anio": 2007, "millaje": 190000, "precio": 3500},
            {"fuente": "manual", "id_fuente": "c", "marca": "Honda", "modelo": "Civic", "anio": 2010, "millaje": 160000, "precio": 6000},   # año lejos
            {"fuente": "manual", "id_fuente": "d", "marca": "Honda", "modelo": "Accord", "anio": 2005, "millaje": 170000, "precio": 3000},  # otro modelo
            {"fuente": "manual", "id_fuente": "e", "marca": "Honda", "modelo": "Civic", "anio": 2005, "millaje": 60000, "precio": 5000},    # millaje lejos
            {"fuente": "manual", "id_fuente": "f", "marca": "Honda", "modelo": "Civic", "anio": 2005, "millaje": 170000, "precio": 1},      # precio trampa
            {"anuncio": {"fuente": "ebay", "id_fuente": "g", "marca": "Honda", "modelo": "Civic", "anio": 2006, "millaje": None, "precio": 3100}},
        ]
        a = civic()
        filas.append({"fuente": a.fuente, "id_fuente": a.id_fuente, "marca": "Honda", "modelo": "Civic",
                      "anio": 2005, "millaje": 170000, "precio": 1900})  # el mismo anuncio
        with RedFalsa({}) as red:
            precios = C.comparables(a, CONFIG, {}, base=BaseFalsa(filas))
        self.assertEqual(red.pedidos, [])
        self.assertEqual(precios, [2800.0, 3500.0, 3100.0])

    def test_fallback_listar_pide_solo_aptos(self):
        base = BaseFalsa([])
        C.comparables(civic(), CONFIG, {}, base=base)
        filtros = base.ultimos_kw["filtros"]
        self.assertTrue(filtros["para_comparables"])
        self.assertFalse(filtros["incluir_demo"])
        self.assertEqual((filtros["marca"], filtros["modelo"]), ("Honda", "Civic"))

    def test_usa_base_comparables_si_existe(self):
        llamadas = []

        class BaseNueva:
            def comparables(self, marca, modelo, anio, excluir_clave=None, margen_anios=2, incluir_demo=False):
                llamadas.append((marca, modelo, anio, excluir_clave, margen_anios, incluir_demo))
                return [2600.0, 50.0, 3100.0]

            def listar(self, *a, **k):
                raise AssertionError("no debería usar listar si hay comparables()")

        a = civic()
        self.assertEqual(C.comparables(a, CONFIG, {}, base=BaseNueva()), [2600.0, 3100.0])
        self.assertEqual(llamadas, [("Honda", "Civic", 2005, a.clave, 2, False)])
        a.fuente = "demo"
        C.comparables(a, CONFIG, {}, base=BaseNueva())
        self.assertTrue(llamadas[-1][5])  # un anuncio demo sí puede compararse con otros demo
        self.assertEqual(llamadas[-1][3], "demo:" + a.id_fuente)

    def test_base_comparables_rota_cae_a_listar(self):
        class BaseRota(BaseFalsa):
            def comparables(self, *a, **k):
                raise RuntimeError("tabla vieja")

        filas = [{"fuente": "x", "id_fuente": "1", "marca": "Honda", "modelo": "Civic", "anio": 2006,
                  "millaje": 160000, "precio": 2750}]
        self.assertEqual(C.comparables(civic(), CONFIG, {}, base=BaseRota(filas)), [2750.0])

    def test_con_la_base_real_de_cris_2(self):
        try:
            from cazacarros.db import Base
        except ImportError:
            self.skipTest("cazacarros.db todavía no existe")
        base = Base(":memory:")
        try:
            a = civic()
            base.guardar_anuncio(a)  # el mismo anuncio no cuenta
            base.guardar_anuncio(manual.desde_texto("2006 Honda Civic EX $2,800 150k miles clean title"))
            base.guardar_anuncio(manual.desde_texto("2004 Honda Civic DX $2,400 180k miles"))
            base.guardar_anuncio(manual.desde_texto("2005 Honda Civic LX $1,200 salvage title 160k miles"))
            base.guardar_anuncio(manual.desde_texto("2011 Honda Civic LX $6,500 90k miles"))      # año lejos
            base.guardar_anuncio(manual.desde_texto("2005 Honda Accord LX $2,900 170k miles"))    # otro modelo
            demo = manual.desde_texto("2005 Honda Civic EX $3,300 150k miles")
            demo.fuente = "demo"
            base.guardar_anuncio(demo)
            precios = sorted(C.comparables(a, CONFIG, {}, base=base))
            self.assertEqual(precios, [2400.0, 2800.0])
            a.fuente = "demo"
            self.assertIn(3300.0, C.comparables(a, CONFIG, {}, base=base))
        finally:
            base.cerrar()

    def test_objetos_y_firma_vieja(self):
        otro = manual.desde_texto("2006 Honda Civic EX $2,700 160k miles")
        base = BaseFalsa([otro], firma_vieja=True)
        self.assertEqual(C.comparables(civic(), CONFIG, {}, base=base), [2700.0])
        self.assertEqual(base.llamadas, 2)

    def test_marketcheck_falla_usa_la_base(self):
        filas = [{"fuente": "x", "id_fuente": "1", "marca": "Honda", "modelo": "Civic", "anio": 2005,
                  "millaje": 165000, "precio": 2950}]
        with RedFalsa({"marketcheck.com": 500}):
            precios = C.comparables(civic(), CONFIG, SECRETOS, base=BaseFalsa(filas))
        self.assertEqual(precios, [2950.0])

    def test_sin_marca_o_sin_base(self):
        sin_marca = manual.desde_texto("carro barato $900")
        self.assertEqual(C.comparables(sin_marca, CONFIG, SECRETOS), [])
        self.assertEqual(C.comparables(civic(), dict(CONFIG, db="no-existe.db"), {}), [])



def _pagina(start, n=50, total=100, modelo="Civic"):
    base = fixture("marketcheck_ejemplo.json")["listings"][0]
    ls = []
    for i in range(n):
        l = dict(base, id=f"x{start + i}", vin=f"1HGES16575L{start + i:06d}", price=1500 + i * 10,
                 miles=150000 + i * 1000)
        l["build"] = dict(base["build"], model=modelo)
        ls.append(l)
    return {"num_found": total, "listings": ls}


class TestCuotaMarketcheck(unittest.TestCase):
    """G4 de GLaDOS: una búsqueda de 100 anuncios gastaba 102 llamadas (el plan gratis da 500 al mes)."""

    def setUp(self):
        marketcheck.terminar_sesion()

    def tearDown(self):
        marketcheck.terminar_sesion()

    def test_busqueda_de_100_anuncios_gasta_3_llamadas(self):
        comps = {"num_found": 3, "listings": [{"price": 4000, "miles": 160000}, {"price": 4200, "miles": 170000},
                                              {"price": 4400, "miles": 180000}]}
        red = RedFalsa({"make=Honda": comps, "SEQ:/search/car/active": [_pagina(0), _pagina(50)]})
        with red:
            anuncios = marketcheck.Marketcheck().buscar(CONFIG, SECRETOS)
            for a in anuncios:  # como hace evaluar(): comparables por cada anuncio
                self.assertEqual(C.comparables(a, CONFIG, SECRETOS), [4000.0, 4200.0, 4400.0])
        self.assertEqual(len(anuncios), 100)
        self.assertEqual(len(red.pedidos), 3)  # 2 páginas + 1 de comparables para todo el grupo Civic 2005
        r = marketcheck.resumen_sesion()
        self.assertEqual((r["llamadas"], r["desde_cache"], r["bloqueadas"]), (3, 99, 0))
        self.assertIn("3 de 10 llamadas", marketcheck.informe_llamadas())

    def test_tope_por_busqueda_y_despues_usa_la_base(self):
        cfg = dict(CONFIG, marketcheck_max_llamadas=3, marketcheck_paginas=1)
        comps = {"listings": [{"price": 3000, "miles": 150000}]}
        filas = [{"fuente": "manual", "id_fuente": "z", "marca": "Honda", "modelo": "Accord", "anio": 2006,
                  "millaje": 150000, "precio": 3333}]
        red = RedFalsa({"/search/car/active?api_key=clave-de-prueba-xyz&car_type=used&make": comps,
                        "/search/car/active": _pagina(0, n=10, total=10)})
        with red:
            marketcheck.Marketcheck().buscar(cfg, SECRETOS)  # 1 llamada
            for anio in (2004, 2005):                         # 2 grupos distintos -> 2 llamadas (tope 3)
                a = manual.desde_texto(f"{anio} Honda Accord $1,900 150k miles")
                self.assertEqual(C.comparables(a, cfg, SECRETOS), [3000.0])
            a = manual.desde_texto("2006 Honda Accord $1,900 150k miles")  # tope: sale de la base, sin red
            with self.assertLogs("cazacarros.fuentes.marketcheck", level="WARNING"):
                self.assertEqual(C.comparables(a, cfg, SECRETOS, base=BaseFalsa(filas)), [3333.0])
        self.assertEqual(len(red.pedidos), 3)
        r = marketcheck.resumen_sesion()
        self.assertEqual((r["llamadas"], r["bloqueadas"]), (3, 1))

    def test_tope_corta_las_paginas(self):
        with RedFalsa({"SEQ:/search/car/active": [_pagina(0)]}) as red:
            anuncios = marketcheck.Marketcheck().buscar(dict(CONFIG, marketcheck_max_llamadas=1), SECRETOS)
        self.assertEqual((len(red.pedidos), len(anuncios)), (1, 50))

    def test_millaje_se_filtra_en_memoria(self):
        comps = {"listings": [{"price": 5500, "miles": 60000}, {"price": 2600, "miles": 250000},
                              {"price": 2400, "miles": 270000}, {"price": 2500}]}
        with RedFalsa({"SEQ:marketcheck.com": [comps]}) as red:
            lejos = manual.desde_texto("2006 Honda Civic LX $1,500 265,000 miles")
            cerca = manual.desde_texto("2006 Honda Civic EX $3,000 70,000 miles")
            self.assertEqual(C.comparables(lejos, CONFIG, SECRETOS), [2600.0, 2400.0, 2500.0])
            self.assertEqual(C.comparables(cerca, CONFIG, SECRETOS), [5500.0, 2500.0])
        self.assertEqual(len(red.pedidos), 1)

    def test_la_cache_no_sobrevive_a_la_busqueda(self):
        comps = {"listings": [{"price": 4000, "miles": 150000}]}
        with RedFalsa({"SEQ:marketcheck.com": [comps, comps]}) as red:
            with marketcheck.sesion(CONFIG) as s:
                C.comparables(civic(), CONFIG, SECRETOS)
                C.comparables(civic(), CONFIG, SECRETOS)
                self.assertEqual(s.resumen()["llamadas"], 1)
            self.assertIsNone(marketcheck.resumen_sesion())  # sesión cerrada: caché borrada
            C.comparables(civic(), CONFIG, SECRETOS)
        self.assertEqual(len(red.pedidos), 2)


if __name__ == "__main__":
    unittest.main()
