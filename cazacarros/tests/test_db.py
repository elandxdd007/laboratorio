import os
import tempfile
import unittest

from cazacarros.db import Base
from cazacarros.evaluar import evaluar
from tests.ayuda_nucleo import COMPARABLES, anuncio, config_prueba, fixtures

CFG = config_prueba()


class TestBase(unittest.TestCase):
    def setUp(self):
        self.base = Base(":memory:")

    def tearDown(self):
        self.base.cerrar()

    def test_guardar_y_obtener(self):
        a = anuncio("hola", id_fuente="1", precio=1500.0, fotos=["a"], datos_extra={"x": 1})
        self.assertTrue(self.base.guardar_anuncio(a))
        b = self.base.obtener_anuncio("prueba:1")
        self.assertEqual(b.precio, 1500.0)
        self.assertEqual(b.fotos, ["a"])
        self.assertEqual(b.datos_extra, {"x": 1})
        self.assertIsNone(self.base.obtener_anuncio("nada:0"))

    def test_historial_solo_si_cambia(self):
        a = anuncio("x", id_fuente="1", precio=2000.0, fecha_visto="2026-12-20T10:00:00+00:00")
        self.base.guardar_anuncio(a)
        a.fecha_visto = "2026-12-21T10:00:00+00:00"
        self.assertFalse(self.base.guardar_anuncio(a))
        a.precio, a.fecha_visto = 1800.0, "2026-12-22T10:00:00+00:00"
        self.assertTrue(self.base.guardar_anuncio(a))
        h = self.base.historial_precios("prueba:1")
        self.assertEqual([x["precio"] for x in h], [2000.0, 1800.0])
        self.assertEqual(h[1]["fecha"], "2026-12-22T10:00:00+00:00")

    def test_evaluacion_y_listar(self):
        fx = fixtures()
        for clave in ("bueno-civic", "bomba-agua-corolla", "flood-corolla", "espanol-sentra"):
            a = fx[clave]
            evaluar(a, CFG, {}, base=self.base, enriquecer=False,
                    comparables=COMPARABLES.get(a.modelo or "Sentra"))
        todos = self.base.listar()                                   # por defecto vienen todos
        self.assertEqual(len(todos), 4)
        lista = self.base.listar(filtros={"incluir_descartados": False})
        claves = [x["clave"] for x in lista]
        self.assertNotIn("prueba:flood-corolla", claves)
        self.assertEqual(len(claves), 3)
        puntajes = [x["puntaje"] for x in todos]
        self.assertEqual(puntajes, sorted(puntajes, reverse=True))
        self.assertIsNotNone(lista[0]["evaluacion"]["explicacion"])
        self.assertEqual(lista[0]["anuncio"]["clave"], lista[0]["clave"])
        self.assertIsInstance(lista[0]["anuncio"]["fotos"], list)
        self.assertEqual(len(self.base.listar(filtros={"limite": 2})), 2)
        self.assertEqual(len(self.base.listar(filtros={"marca": "toyota"})), 2)
        self.assertEqual(len(self.base.listar(filtros={"transmision": "manual"})), 2)
        self.assertEqual(len(self.base.listar(filtros={"puntaje_min": 101})), 0)
        self.assertEqual(len(self.base.listar(filtros={"puntaje_min": 1})), 3)
        self.assertEqual(len(self.base.listar(filtros={"texto": "water pump"})), 1)
        por_precio = self.base.listar(orden="precio")
        self.assertEqual([x["precio"] for x in por_precio], sorted(x["precio"] for x in por_precio))
        ev = self.base.obtener_evaluacion("prueba:bueno-civic")
        self.assertFalse(ev.descartado)
        self.assertEqual(self.base.listar(orden="'; DROP TABLE anuncios; --")[0]["clave"], lista[0]["clave"])

    def test_comparables_guardados(self):
        for i, precio in enumerate([3000, 3500, 4000]):
            self.base.guardar_anuncio(anuncio("x", id_fuente=str(i), marca="Honda", modelo="Civic", anio=2007,
                                              precio=float(precio)))
        self.base.guardar_anuncio(anuncio("x", id_fuente="viejo", marca="Honda", modelo="Civic", anio=1998,
                                          precio=900.0))
        self.assertEqual(sorted(self.base.comparables("Honda", "Civic", 2008, excluir_clave="prueba:0")), [3500.0, 4000.0])

    def test_transacciones_y_resultados(self):
        a = fixtures()["bueno-civic"]
        ev = evaluar(a, CFG, {}, base=self.base, enriquecer=False, comparables=COMPARABLES["Civic"])
        self.base.registrar_transaccion(a.clave, "compra", 1500, "2026-12-27", "pagué en efectivo")
        self.base.registrar_transaccion(a.clave, "reparación", 120, "2026-12-28")
        self.base.registrar_transaccion(a.clave, "otro", 150, "2026-12-28", "título y registro")
        r = self.base.resultados()[0]
        self.assertFalse(r["vendido"])
        self.assertIsNone(r["ganancia_real"])
        self.base.registrar_transaccion(a.clave, "venta", 3900, "2027-01-10")
        r = self.base.resultados()[0]
        self.assertEqual(r["ganancia_real"], 3900 - 1500 - 120 - 150)
        self.assertEqual(self.base.ventas_en_anio(2027), 1)
        self.assertEqual(self.base.ventas_en_anio(2026), 0)
        self.assertAlmostEqual(r["diferencia"], r["ganancia_real"] - ev.ganancia)
        self.assertEqual(len(self.base.transacciones(a.clave)), 4)
        with self.assertRaises(ValueError):
            self.base.registrar_transaccion(a.clave, "regalo", 10)
        with self.assertRaises(ValueError):
            self.base.registrar_transaccion(a.clave, "compra", -10)

    def test_archivo_en_disco(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "sub", "c.db")
            with Base(ruta) as b:
                b.guardar_anuncio(anuncio("x", id_fuente="1"))
            with Base(ruta) as b:
                self.assertIsNotNone(b.obtener_anuncio("prueba:1"))


if __name__ == "__main__":
    unittest.main()
