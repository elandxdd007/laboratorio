"""Pruebas que reproducen las fallas que encontró GLaDOS en el núcleo (vuelta 2) y quedan pasando."""

import json
import os
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta
from unittest import mock

from cazacarros.config import ErrorConfig, cargar_config
from cazacarros.db import Base
from cazacarros.evaluar import evaluar, merece_alerta
from cazacarros.ganancia import tarifa_subasta
from cazacarros.reglas import descartes, senales
from tests.ayuda_nucleo import anuncio, config_prueba

CFG = config_prueba()
CIVIC = "2006 Honda Civic LX sedan 5 speed manual. Runs and drives. Clean title in my name. Must sell OBO."


def civic(id_fuente, precio, millaje, texto=CIVIC, **kw):
    return anuncio(texto, id_fuente=id_fuente, titulo="2006 Honda Civic LX", marca="Honda", modelo="Civic",
                   anio=2006, precio=float(precio), millaje=millaje, distancia_millas=5.0, **kw)


class G1PocosComparables(unittest.TestCase):
    def test_un_comparable_no_alerta(self):
        for comps in ([4200], [4000, 4400]):
            ev = evaluar(civic("g1", 1500, 150000), CFG, {}, enriquecer=False, comparables=comps)
            self.assertLessEqual(ev.puntaje, 69, comps)
            self.assertFalse(merece_alerta(ev, CFG))
        ev = evaluar(civic("g1", 1500, 150000), CFG, {}, enriquecer=False, comparables=[4000, 4200, 4400])
        self.assertTrue(merece_alerta(ev, CFG))


class G2Millaje(unittest.TestCase):
    def setUp(self):
        self.base = Base(":memory:")
        for i, p in enumerate([5200, 5500, 5800]):
            self.base.guardar_anuncio(civic(f"bajo{i}", p, 60000, texto="one owner, clean title"))
        self.base.guardar_anuncio(civic("sin_millas", 5000, None, texto="clean title"))

    def tearDown(self):
        self.base.cerrar()

    def test_base_filtra_millaje(self):
        self.assertEqual(len(self.base.comparables("Honda", "Civic", 2006)), 4)                 # sin millaje: no filtra
        self.assertEqual(self.base.comparables("Honda", "Civic", 2006, millaje=265000), [])
        self.assertEqual(len(self.base.comparables("Honda", "Civic", 2006, millaje=90000)), 3)
        self.assertEqual(len(self.base.comparables("Honda", "Civic", 2006, millaje=90000, margen_millas=20000)), 0)

    def test_escenario_glados(self):
        ev = evaluar(civic("alto", 1500, 265000), CFG, {}, base=self.base, enriquecer=False)
        self.assertEqual(ev.n_comparables, 0)
        self.assertIsNone(ev.valor_reventa)
        self.assertFalse(merece_alerta(ev, CFG))

    def test_millaje_llega_aunque_la_fuente_no_lo_pase(self):
        """fuentes/comparables.py (Cris 3) llama base.comparables sin millaje: la vista de evaluar lo agrega."""
        llamadas = []

        def comparables(a, config, secretos, base=None):
            llamadas.append(True)
            return base.comparables(a.marca, a.modelo, a.anio, excluir_clave=a.clave, incluir_demo=False,
                                    margen_anios=2)
        mod = types.ModuleType("cazacarros.fuentes.comparables")
        mod.comparables = comparables
        paquete = types.ModuleType("cazacarros.fuentes")
        paquete.comparables = mod
        with mock.patch.dict(sys.modules, {"cazacarros.fuentes": paquete, "cazacarros.fuentes.comparables": mod}):
            ev = evaluar(civic("alto", 1500, 265000), CFG, {}, base=self.base, enriquecer=False)
            self.assertTrue(llamadas)
            self.assertEqual(ev.n_comparables, 0)
            ev = evaluar(civic("medio", 1500, 80000), CFG, {}, base=self.base, enriquecer=False)
            self.assertEqual(ev.n_comparables, 3)


class G3MotorConReglaApagada(unittest.TestCase):
    def test_suma_costo_y_riesgo(self):
        apagada = config_prueba(descartar_motor_transmision=False)
        for texto, clave in (("transmission slipping", "transmision_danada"), ("engine knocking", "motor_danado")):
            a = civic("m", 1200, 150000, texto=f"{texto}, clean title")
            ev = evaluar(a, apagada, {}, enriquecer=False, comparables=[4000, 4200, 4400])
            self.assertIn(clave, ev.fallas_detectadas)
            self.assertGreaterEqual(ev.reparacion_estimada, 500)
            self.assertTrue(any(r.startswith("Falla grave") for r in ev.senales_riesgo))
            self.assertTrue(ev.descartado)                       # supera la reparación máxima de $600
            self.assertTrue(any("Reparación estimada" in m for m in ev.motivos_descarte))
            self.assertFalse(merece_alerta(ev, apagada))
            # con un tope de reparación más alto ya no se descarta, pero pesa en el puntaje
            amplia = config_prueba(descartar_motor_transmision=False, reparacion_max=3000)
            ev2 = evaluar(a, amplia, {}, enriquecer=False, comparables=[4000, 4200, 4400])
            sana = evaluar(civic("s", 1200, 150000, texto="runs, clean title"), amplia, {}, enriquecer=False,
                           comparables=[4000, 4200, 4400])
            self.assertFalse(ev2.descartado)
            self.assertLess(ev2.puntaje, sana.puntaje - 10)

    def test_regla_prendida_un_solo_motivo(self):
        ev = evaluar(civic("m", 1200, 150000, texto="transmission slipping"), CFG, {}, enriquecer=False,
                     comparables=[4000, 4200, 4400])
        self.assertEqual(sum("ransmisión" in m for m in ev.motivos_descarte), 2)  # la regla + reparación > máx
        self.assertFalse(any(m.startswith("Falla grave de motor") for m in ev.motivos_descarte))


class G5Marketcheck(unittest.TestCase):
    def test_no_quedan_citas_ni_precio(self):
        texto = "Runs great, small dent rear bumper, must sell, SECRETO_TEXTO_MC, check engine light on"
        a = civic("mc9", 6437, 150000, texto=texto, fuente="marketcheck", datos_extra={"precio_anterior": 7000})
        with Base(":memory:") as base:
            ev = evaluar(a, CFG, {}, base=base, enriquecer=False, comparables=[9000, 9500, 9900])
            datos = base.con.execute("SELECT datos FROM evaluaciones WHERE clave = ?", (a.clave,)).fetchone()[0]
        self.assertTrue(ev.descartado)                          # pasa del precio máximo
        for prohibido in ("SECRETO_TEXTO_MC", "small dent", "«", "6437", "6,437", "7,000"):
            self.assertNotIn(prohibido, datos, prohibido)
        self.assertIn("Precio por encima del máximo", datos)

    def test_guardar_evaluacion_limpia_citas_igual(self):
        """Aunque alguien arme la Evaluacion a mano con citas, la base no las guarda para Marketcheck."""
        ev = evaluar(civic("mc8", 1500, 150000, texto="flood car"), CFG, {}, enriquecer=False,
                     comparables=[4000, 4200, 4400])
        ev.clave = "marketcheck:mc8"
        with Base(":memory:") as base:
            base.guardar_anuncio(civic("mc8", 1500, 150000, fuente="marketcheck"))
            base.guardar_evaluacion(ev)
            self.assertNotIn("«", json.dumps(base.obtener_evaluacion("marketcheck:mc8").a_dict(), ensure_ascii=False))


class Menores(unittest.TestCase):
    def test_m5_ebay_sin_prima(self):
        self.assertEqual(tarifa_subasta(1600, CFG, "ebay"), 0.0)
        a = civic("e", 1600, 150000, fuente="ebay", es_subasta=True)
        ev = evaluar(a, CFG, {}, enriquecer=False, comparables=[4000, 4200, 4400])
        self.assertEqual(ev.costos["tarifas_subasta"], 0.0)
        a = civic("c", 1600, 150000, fuente="copart", es_subasta=True)
        ev = evaluar(a, CFG, {}, enriquecer=False, comparables=[4000, 4200, 4400])
        self.assertEqual(ev.costos["tarifas_subasta"], round(1600 * 0.15 + 258, 2))

    def test_m6_subasta_barata_no_es_estafa(self):
        for precio in (1000, 150):
            a = civic("s", precio, 140000, texto="run and drive, clean title", es_subasta=True, fuente="copart")
            self.assertEqual(descartes(a, CFG, valor_mercado=4200), [], precio)
        self.assertTrue(descartes(civic("p", 1000, 140000, texto="runs"), CFG, valor_mercado=4200))

    def test_m7_config_con_bom_o_rota(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "config.toml")
            with open(p, "wb") as fh:
                fh.write(b'\xef\xbb\xbfzip = "77002"\nradio_millas = 30\n')
            self.assertEqual(cargar_config(p)["zip"], "77002")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write('zip = "77002"\nradio_millas = = 30\n')
            with self.assertRaises(ErrorConfig) as ctx:
                cargar_config(p)
            msg = str(ctx.exception)
            self.assertIn("línea 2", msg)
            self.assertIn("radio_millas = = 30", msg)
            self.assertIsInstance(ctx.exception, ValueError)

    def test_m10_sin_fotos_no_cuenta_en_manual(self):
        for kw in ({"fuente": "manual"}, {"fuente": "craigslist"}, {"fuente": "otro", "datos_extra": {"modo": "manual"}}):
            pos = " ".join(senales(civic("m", 1500, 150000, fotos=[], **kw), CFG)[0])
            self.assertNotIn("fotos", pos.lower(), kw)
        pos = " ".join(senales(civic("e", 1500, 150000, fotos=[], fuente="ebay"), CFG)[0])
        self.assertIn("Sin fotos", pos)

    def test_m11_marca_no_se_repite(self):
        a = anuncio("runs and drives", titulo="2011 Mazda 3 hatchback", precio=1800.0)
        ev = evaluar(a, CFG, {}, enriquecer=False, comparables=[5000, 5200, 5400])
        self.assertIn("2011 Mazda3", ev.explicacion)
        self.assertNotIn("Mazda Mazda3", ev.explicacion + " ".join(ev.senales_positivas))
        self.assertIn("Honda Civic", evaluar(civic("c", 1500, 150000), CFG, {}, enriquecer=False,
                                             comparables=[4000, 4200, 4400]).explicacion)

    def test_m20_fecha_sin_zona_es_hora_local(self):
        with Base(":memory:") as base:
            hace_2h_local = (datetime.now() - timedelta(hours=2)).replace(microsecond=0).isoformat()  # sin zona
            hace_7h_local = (datetime.now() - timedelta(hours=7)).replace(microsecond=0).isoformat()
            self.assertFalse(base.esta_vencido("ebay", hace_2h_local))
            self.assertTrue(base.esta_vencido("ebay", hace_7h_local))


if __name__ == "__main__":
    unittest.main()
