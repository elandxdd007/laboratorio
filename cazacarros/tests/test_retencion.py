"""Políticas de retención por fuente, comparables limpios, borrar_fuente y ventas del año (núcleo, Cris 2)."""

import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from cazacarros.db import Base, normalizar_fecha, ttl_horas
from cazacarros.evaluar import evaluar
from tests.ayuda_nucleo import anuncio, config_prueba

CFG = config_prueba()
AHORA = datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)


def iso(horas_atras: float) -> str:
    return (AHORA - timedelta(hours=horas_atras)).isoformat()


def corolla(id_fuente, precio, fuente="prueba", texto="runs and drives", **kw):
    return anuncio(texto, id_fuente=id_fuente, fuente=fuente, titulo="2008 Toyota Corolla", marca="Toyota",
                   modelo="Corolla", anio=2008, precio=float(precio), fecha_visto=kw.pop("fecha_visto", iso(1)), **kw)


class TestPoliticas(unittest.TestCase):
    def setUp(self):
        self.base = Base(":memory:")
        self.base.reloj = lambda: AHORA

    def tearDown(self):
        self.base.cerrar()

    def test_politicas_por_defecto_y_config(self):
        self.assertEqual(CFG["retencion"]["marketcheck"], "solo_evaluacion")
        self.assertEqual(CFG["retencion"]["ebay"], "6h")
        self.assertEqual(self.base.politica("Marketcheck"), "solo_evaluacion")
        self.assertEqual(self.base.politica("ebay"), "6h")
        self.assertEqual(self.base.politica("manual"), "completo")
        self.assertEqual(self.base.politica("craigslist"), "completo")
        with Base(":memory:", retencion={"craigslist": "2d"}) as b:
            self.assertEqual(b.politica("craigslist"), "2d")
            self.assertEqual(b.politica("ebay"), "6h")
        self.assertEqual(ttl_horas("6h"), 6)
        self.assertEqual(ttl_horas("2d"), 48)
        self.assertIsNone(ttl_horas("completo"))

    def test_marketcheck_solo_evaluacion(self):
        a = corolla("mc1", 1500, fuente="marketcheck", fotos=["x.jpg"], datos_extra={"crudo": {"a": 1}},
                    url="https://ejemplo.invalid/mc1")
        self.assertFalse(self.base.guardar_anuncio(a))
        ev = evaluar(a, CFG, {}, base=self.base, enriquecer=False, comparables=[4000, 4200, 4400])
        g = self.base.obtener_anuncio("marketcheck:mc1")
        self.assertEqual((g.url, g.fuente, g.id_fuente), ("https://ejemplo.invalid/mc1", "marketcheck", "mc1"))
        self.assertEqual(g.texto, "")
        self.assertEqual(g.titulo, "")
        self.assertIsNone(g.precio)
        self.assertIsNone(g.marca)
        self.assertEqual(g.fotos, [])
        self.assertEqual(g.datos_extra, {})
        self.assertEqual(self.base.historial_precios("marketcheck:mc1"), [])
        self.assertEqual(self.base.obtener_evaluacion("marketcheck:mc1").puntaje, ev.puntaje)   # la nuestra sí
        self.assertEqual(self.base.comparables("Toyota", "Corolla", 2008), [])

    def test_marketcheck_viejo_se_limpia(self):
        """Si una base vieja tenía datos completos de Marketcheck, al volver a guardarlo se borran."""
        with Base(":memory:", retencion={"marketcheck": "completo"}) as b:
            b.guardar_anuncio(corolla("mc2", 1500, fuente="marketcheck"))
            b.retencion["marketcheck"] = "solo_evaluacion"
            b.guardar_anuncio(corolla("mc2", 1500, fuente="marketcheck"))
            self.assertIsNone(b.obtener_anuncio("marketcheck:mc2").precio)
            self.assertEqual(b.historial_precios("marketcheck:mc2"), [])

    def test_ebay_vence_a_las_6_horas(self):
        self.base.guardar_anuncio(corolla("e1", 1500, fuente="ebay", fecha_visto=iso(2)))
        self.base.guardar_anuncio(corolla("e2", 1600, fuente="ebay", fecha_visto=iso(7)))
        self.base.guardar_anuncio(corolla("m1", 1700, fuente="manual", fecha_visto=iso(500)))
        vencidos = {f["clave"]: f["vencido"] for f in self.base.listar()}
        self.assertEqual(vencidos, {"ebay:e1": False, "ebay:e2": True, "manual:m1": False})
        self.assertEqual({f["clave"] for f in self.base.listar(filtros={"ocultar_vencidos": True})},
                         {"ebay:e1", "manual:m1"})
        self.assertEqual(self.base.purgar_vencidos(), 1)
        self.assertIsNone(self.base.obtener_anuncio("ebay:e2"))
        self.assertEqual(self.base.historial_precios("ebay:e2"), [])
        self.assertIsNotNone(self.base.obtener_anuncio("manual:m1"))
        self.assertEqual(self.base.purgar_vencidos(), 0)


class TestComparablesLimpios(unittest.TestCase):
    def setUp(self):
        self.base = Base(":memory:")
        self.base.reloj = lambda: AHORA
        comp = [4000, 4200, 4400]
        evaluar(corolla("bueno1", 2000), CFG, {}, base=self.base, enriquecer=False, comparables=comp)
        evaluar(corolla("caro", 4300, texto="runs great, clean title"), CFG, {}, base=self.base,
                enriquecer=False, comparables=comp)                                    # descartado solo por precio
        evaluar(corolla("flood", 1500, texto="flood car"), CFG, {}, base=self.base, enriquecer=False, comparables=comp)
        evaluar(corolla("salv", 1400, texto="runs"), CFG, {}, base=self.base, enriquecer=False, comparables=comp)
        self.base.con.execute("UPDATE anuncios SET estado_titulo = 'salvage' WHERE clave = 'prueba:salv'")
        self.base.guardar_anuncio(corolla("d1", 9999, fuente="demo"))
        self.base.guardar_anuncio(corolla("ev", 3333, fuente="ebay", fecha_visto=iso(10)))
        self.base.guardar_anuncio(corolla("ef", 3700, fuente="ebay", fecha_visto=iso(1)))

    def tearDown(self):
        self.base.cerrar()

    def test_comparables(self):
        self.assertEqual(sorted(self.base.comparables("Toyota", "Corolla", 2008)), [2000.0, 3700.0, 4300.0])
        self.assertIn(9999.0, self.base.comparables("Toyota", "Corolla", 2008, incluir_demo=True))

    def test_listar_para_comparables(self):
        claves = {f["clave"] for f in self.base.listar(filtros={"para_comparables": True})}
        self.assertEqual(claves, {"prueba:bueno1", "prueba:caro", "ebay:ef"})
        self.assertEqual(len(self.base.listar()), 7)            # listar normal sigue trayendo todo

    def test_evaluar_usa_comparables_limpios(self):
        a = corolla("nuevo", 1500)
        ev = evaluar(a, CFG, {}, base=self.base, enriquecer=False)
        self.assertEqual(ev.n_comparables, 3)
        self.assertEqual(ev.valor_reventa, 3700.0)


class TestBorrarYVentas(unittest.TestCase):
    def setUp(self):
        self.base = Base(":memory:")

    def tearDown(self):
        self.base.cerrar()

    def test_borrar_fuente(self):
        for i in range(3):
            evaluar(corolla(f"d{i}", 1500, fuente="demo"), CFG, {}, base=self.base, enriquecer=False,
                    comparables=[4000, 4200, 4400])
        self.base.guardar_anuncio(corolla("real", 1500, fuente="manual"))
        self.base.registrar_transaccion("demo:d0", "compra", 1000, "2026-12-01")
        self.assertEqual(self.base.borrar_fuente("demo"), 3)
        self.assertEqual([f["clave"] for f in self.base.listar()], ["manual:real"])
        self.assertIsNone(self.base.obtener_evaluacion("demo:d0"))
        self.assertEqual(self.base.historial_precios("demo:d0"), [])
        self.assertEqual(len(self.base.transacciones()), 1)        # lo registrado a mano no se toca
        self.assertEqual(self.base.borrar_fuente("demo"), 0)

    def test_ventas_del_anio_calendario(self):
        b = self.base
        b.registrar_transaccion("x:1", "venta", 3000, "2026-01-01")
        b.registrar_transaccion("x:2", "venta", 3000, "12/31/2026")         # formato de EE. UU.
        b.registrar_transaccion("x:2", "venta", 500, "2026-12-31", "saldo")  # mismo carro: cuenta una vez
        b.registrar_transaccion("x:3", "venta", 3000, "2027-01-01")
        b.registrar_transaccion("x:4", "venta", 3000, "2025-12-31T23:00:00")
        b.registrar_transaccion("x:5", "compra", 1000, "2026-06-01")
        self.assertEqual(b.ventas_en_anio(2026), 2)
        self.assertEqual(b.ventas_en_anio(2027), 1)
        self.assertEqual(b.ventas_en_anio(2025), 1)
        self.assertEqual([t["fecha"] for t in b.transacciones("x:2")], ["2026-12-31", "2026-12-31"])
        with self.assertRaises(ValueError):
            b.registrar_transaccion("x:6", "venta", 10, "mañana")

    def test_normalizar_fecha(self):
        self.assertEqual(normalizar_fecha("2026-12-27T10:00:00+00:00"), "2026-12-27")
        self.assertEqual(normalizar_fecha("01/02/2027"), "2027-01-02")
        self.assertEqual(len(normalizar_fecha(None)), 10)


class TestBaseDesdeConfig(unittest.TestCase):
    def test_desde_config_y_comparables_sin_base(self):
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "c.db")
            cfg = config_prueba(db=ruta, retencion={"predeterminada": "completo", "manual": "solo_evaluacion"})
            with Base.desde_config(cfg) as b:
                self.assertEqual(b.politica("manual"), "solo_evaluacion")
                for i, p in enumerate([4000, 4200, 4400]):
                    b.guardar_anuncio(corolla(f"c{i}", p))
            # evaluar sin base: abre la del config para comparables (limpios) y la cierra
            ev = evaluar(corolla("n", 1500), cfg, {}, enriquecer=False)
            self.assertEqual(ev.n_comparables, 3)


if __name__ == "__main__":
    unittest.main()
