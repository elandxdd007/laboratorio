import sys
import types
import unittest
from unittest import mock

from cazacarros.db import Base
from cazacarros.evaluar import evaluar, evaluar_lote, merece_alerta
from cazacarros.modelos import Evaluacion
from tests.ayuda_nucleo import COMPARABLES, anuncio, config_prueba, fixtures

CFG = config_prueba()

# id del fixture -> (descartado esperado, texto que debe aparecer en algún motivo)
ESPERADO = {
    "bueno-civic": (False, None),
    "flood-corolla": (True, "agua"),
    "salvage-altima": (True, "salvage"),
    "bomba-agua-corolla": (False, None),
    "pickup-ranger": (True, "pickup"),
    "estafa-accord": (True, "estafa"),
    "caro-mazda3": (True, "máximo"),
    "no-dueno-cobalt": (True, "dueño"),
    "motor-elantra": (True, "motor"),
    "trans-focus": (True, "transmisión"),
    "duplicado-civic": (False, None),
    "espanol-sentra": (False, None),
}


def _sin_red(*a, **k):
    raise AssertionError("las pruebas del núcleo no deben salir a internet")


class TestEvaluar(unittest.TestCase):
    def setUp(self):
        self.parche = mock.patch("urllib.request.urlopen", _sin_red)
        self.parche.start()

    def tearDown(self):
        self.parche.stop()

    def ev(self, a, **kw):
        modelo = a.modelo or "Sentra"
        return evaluar(a, CFG, {}, enriquecer=False, comparables=COMPARABLES[modelo], **kw)

    def test_fixtures(self):
        fx = fixtures()
        self.assertGreaterEqual(len(fx), 8)
        for clave, (desc, texto) in ESPERADO.items():
            ev = self.ev(fx[clave])
            self.assertIsInstance(ev, Evaluacion)
            self.assertEqual(ev.descartado, desc, f"{clave}: {ev.motivos_descarte}")
            if texto:
                self.assertTrue(any(texto in m.lower() for m in ev.motivos_descarte), f"{clave}: {ev.motivos_descarte}")
                self.assertEqual(ev.puntaje, 0)
            lineas = ev.explicacion.split("\n")
            self.assertIn(len(lineas), (3, 4), clave)
            self.assertTrue(ev.checklist)

    def test_buena_oportunidad_completa(self):
        ev = self.ev(fixtures()["bueno-civic"])
        self.assertTrue(merece_alerta(ev, CFG))
        self.assertGreaterEqual(ev.puntaje, 80)
        self.assertEqual(ev.n_comparables, 7)
        self.assertEqual(ev.valor_reventa, 4100.0)
        self.assertEqual(ev.fallas_detectadas, ["frenos_pastillas", "ac_recarga"])
        # Texas: impuesto sobre max(precio, 80 % del SPV); el SPV se aproxima con el valor de reventa
        self.assertEqual(ev.costos["impuesto"], round(max(1800, 0.8 * 4100) * 0.0625, 2))
        self.assertEqual(ev.costos["titulo_registro"], CFG["titulo_registro"])
        self.assertEqual(ev.costos["tarifas_subasta"], 0.0)
        esperado = (4100 - 1800 - ev.reparacion_estimada - ev.costos["impuesto"] - ev.costos["titulo_registro"])
        self.assertAlmostEqual(ev.ganancia, esperado, places=2)
        self.assertLessEqual(ev.reparacion_estimada, CFG["reparacion_max"])
        self.assertTrue(0 < ev.oferta_sugerida < 1800)

    def test_spv_no_aplica_a_dealer_ni_subasta(self):
        a = anuncio("runs and drives", titulo="2008 Toyota Corolla", precio=1500.0, vendedor="dealer")
        ev = evaluar(a, CFG, {}, enriquecer=False, comparables=COMPARABLES["Corolla"])
        self.assertEqual(ev.costos["impuesto"], 1500 * 0.0625)
        a = anuncio("runs and drives", titulo="2008 Toyota Corolla", precio=1500.0, es_subasta=True, fuente="copart")
        ev = evaluar(a, CFG, {}, enriquecer=False, comparables=COMPARABLES["Corolla"])
        self.assertEqual(ev.costos["impuesto"], 1500 * 0.0625)
        self.assertEqual(ev.costos["tarifas_subasta"], round(1500 * 0.15 + 258, 2))
        sin_spv = config_prueba(usar_valor_presuntivo=False)
        a = anuncio("runs and drives", titulo="2008 Toyota Corolla", precio=1500.0)
        ev = evaluar(a, sin_spv, {}, enriquecer=False, comparables=COMPARABLES["Corolla"])
        self.assertEqual(ev.costos["impuesto"], 1500 * 0.0625)

    def test_pocos_comparables_topa_en_69(self):
        a = anuncio("runs and drives, clean title in my name, must sell, OBO, 5 speed manual",
                    titulo="2008 Toyota Corolla", precio=1500.0, distancia_millas=5.0)
        mucho = evaluar(a, CFG, {}, enriquecer=False, comparables=[4500, 4600, 4700])
        self.assertGreater(mucho.puntaje, 69)                    # con 3 comparables sí alerta
        self.assertTrue(merece_alerta(mucho, CFG))
        for comp in ([4600], [4500, 4700]):
            ev = evaluar(a, CFG, {}, enriquecer=False, comparables=comp)
            self.assertEqual(ev.puntaje, 69, comp)
            self.assertEqual(ev.desglose_puntaje.get("tope"), 69)
            self.assertFalse(merece_alerta(ev, CFG))
            self.assertTrue(any(r.startswith("Pocos comparables: el valor de reventa es poco confiable")
                                for r in ev.senales_riesgo))
            self.assertIn("poco confiable", ev.explicacion.split("\n")[0])
            self.assertFalse(ev.explicacion.startswith("SÍ"))

    def test_marketcheck_sin_citas_del_anuncio(self):
        texto = ("Runs and drives but blown engine, flood car from Harvey. Rust on the zzfender. "
                 "Water pump leaking. Doesn't start sometimes. Title not in my name.")
        mc = anuncio(texto, titulo="zztitulo unico", fuente="marketcheck", precio=1500.0)
        ev = evaluar(mc, CFG, {}, enriquecer=False, comparables=COMPARABLES["Corolla"])
        self.assertTrue(ev.descartado)
        todo = " ".join(ev.motivos_descarte + ev.senales_riesgo + ev.senales_positivas + ev.checklist
                        + [ev.explicacion])
        self.assertNotIn("«", todo)
        for frase in ("harvey", "zzfender", "zztitulo", "blown engine", "not in my name"):
            self.assertNotIn(frase, todo.lower(), frase)
        self.assertTrue(any(m.startswith("Inundación o mención de agua") for m in ev.motivos_descarte))
        self.assertTrue(any(m.startswith("Motor dañado") for m in ev.motivos_descarte))
        self.assertTrue(any(m.startswith("El vendedor no es el dueño") for m in ev.motivos_descarte))
        # La misma evaluación de una fuente "completo" sí cita, para que el usuario vea de dónde salió
        man = anuncio(texto, titulo="zztitulo unico", fuente="manual", precio=1500.0)
        ev_m = evaluar(man, CFG, {}, enriquecer=False, comparables=COMPARABLES["Corolla"])
        self.assertIn("«", " ".join(ev_m.motivos_descarte))
        self.assertEqual(len(ev.motivos_descarte), len(ev_m.motivos_descarte))

    def test_sin_precio_no_hay_oferta_ni_ganancia(self):
        """Bug visto en la demo: un anuncio sin precio salía con 'Oferta sugerida $3,400'."""
        a = anuncio("runs and drives, clean title, must sell", titulo="2008 Toyota Corolla", precio=None)
        ev = evaluar(a, CFG, {}, enriquecer=False, comparables=COMPARABLES["Corolla"])
        self.assertIsNone(ev.oferta_sugerida)
        self.assertIsNone(ev.ganancia)
        self.assertLessEqual(ev.puntaje, CFG["tope_puntaje_bajo_minimo"])
        self.assertFalse(merece_alerta(ev, CFG))
        self.assertIn("pedí el precio", ev.explicacion.lower())
        self.assertNotIn("Ofrecer $", ev.explicacion)
        self.assertIn(len(ev.explicacion.split("\n")), (3, 4))
        self.assertTrue(any("Sin precio" in r for r in ev.senales_riesgo))
        # Subasta sin precio todavía: la puja máxima sí tiene sentido
        s = anuncio("runs and drives", titulo="2008 Toyota Corolla", precio=None, es_subasta=True, fuente="copart")
        ev_s = evaluar(s, CFG, {}, enriquecer=False, comparables=COMPARABLES["Corolla"])
        self.assertGreater(ev_s.oferta_sugerida, 0)

    def test_bomba_de_agua_no_es_inundacion(self):
        ev = self.ev(fixtures()["bomba-agua-corolla"])
        self.assertFalse(ev.descartado, ev.motivos_descarte)
        self.assertIn("bomba_agua", ev.fallas_detectadas)

    def test_reparacion_maxima(self):
        a = anuncio("needs struts, AC compressor bad, needs tires", titulo="2008 Toyota Corolla", precio=1200.0)
        ev = evaluar(a, CFG, {}, enriquecer=False, comparables=COMPARABLES["Corolla"])
        self.assertTrue(ev.descartado)
        self.assertTrue(any("Reparación estimada" in m for m in ev.motivos_descarte))

    def test_pocos_comparables_y_ninguno(self):
        a = anuncio("runs and drives", titulo="2008 Toyota Corolla", precio=1500.0)
        ev = evaluar(a, CFG, {}, enriquecer=False, comparables=[4500, 4600])
        self.assertEqual(ev.n_comparables, 2)
        self.assertTrue(any("pocos comparables" in r.lower() for r in ev.senales_riesgo))
        ev = evaluar(a, CFG, {}, enriquecer=False, comparables=[])
        self.assertIsNone(ev.ganancia)
        self.assertLessEqual(ev.puntaje, 50)
        self.assertFalse(merece_alerta(ev, CFG))

    def test_lote_deduplica_y_ordena(self):
        fx = fixtures()
        with mock.patch("cazacarros.evaluar._comparables", lambda a, c, s, b: COMPARABLES.get(a.modelo or "", [])):
            pares = evaluar_lote(list(fx.values()), CFG, {}, enriquecer=False)
        self.assertEqual(len(pares), len(fx) - 1)
        puntajes = [ev.puntaje for _, ev in pares]
        self.assertEqual(puntajes, sorted(puntajes, reverse=True))
        self.assertFalse(pares[0][1].descartado)

    def test_comparables_desde_la_base_si_no_hay_fuente(self):
        with Base(":memory:") as base:
            for i, p in enumerate([4000, 4200, 4400]):
                base.guardar_anuncio(anuncio("x", id_fuente=f"c{i}", titulo="2008 Toyota Corolla", marca="Toyota",
                                             modelo="Corolla", anio=2008, precio=float(p)))
            a = anuncio("runs and drives", id_fuente="nuevo", titulo="2008 Toyota Corolla", precio=1500.0)
            sin_fuentes = types.ModuleType("cazacarros.fuentes")    # paquete falso sin "comparables"
            with mock.patch.dict(sys.modules, {"cazacarros.fuentes": sin_fuentes,
                                               "cazacarros.fuentes.comparables": None}):
                ev = evaluar(a, CFG, {}, base=base, enriquecer=False)
            self.assertEqual(ev.n_comparables, 3)
            self.assertEqual(ev.valor_reventa, 4200.0)
            self.assertIsNotNone(base.obtener_evaluacion("prueba:nuevo"))

    def test_enriquece_con_nhtsa_falso(self):
        nhtsa = types.ModuleType("cazacarros.fuentes.nhtsa")
        nhtsa.decodificar_vin = lambda vin: {"ModelYear": "2007", "Make": "HONDA", "Model": "Civic",
                                             "BodyClass": "Sedan/Saloon"}
        nhtsa.recalls = lambda marca, modelo, anio: [{"Component": "AIR BAGS", "Summary": "prueba"}]
        paquete = types.ModuleType("cazacarros.fuentes")
        paquete.nhtsa = nhtsa
        a = anuncio("runs and drives", titulo="carro en venta", vin="2HGFA16557H000001", precio=1500.0)
        with mock.patch.dict(sys.modules, {"cazacarros.fuentes": paquete, "cazacarros.fuentes.nhtsa": nhtsa}):
            ev = evaluar(a, CFG, {}, enriquecer=True, comparables=COMPARABLES["Civic"])
        self.assertEqual(len(ev.recalls), 1)
        self.assertEqual(ev.vin_decodificado["Make"], "HONDA")
        self.assertTrue(any("Recalls" in r for r in ev.senales_riesgo))
        self.assertTrue(any("Recalls abiertos" in c for c in ev.checklist))
        self.assertTrue(any("Civic" in p for p in ev.senales_positivas))   # el modelo salió del VIN

    def test_nhtsa_que_falla_no_rompe(self):
        nhtsa = types.ModuleType("cazacarros.fuentes.nhtsa")

        def explota(*a, **k):
            raise TimeoutError("sin internet")
        nhtsa.decodificar_vin = explota
        nhtsa.recalls = explota
        paquete = types.ModuleType("cazacarros.fuentes")
        paquete.nhtsa = nhtsa
        a = anuncio("runs and drives", titulo="2007 Honda Civic", vin="2HGFA16557H000001", precio=1500.0)
        with mock.patch.dict(sys.modules, {"cazacarros.fuentes": paquete, "cazacarros.fuentes.nhtsa": nhtsa}):
            ev = evaluar(a, CFG, {}, enriquecer=True, comparables=COMPARABLES["Civic"])
        self.assertIn("_error", ev.vin_decodificado)
        self.assertEqual(ev.recalls, [])
        self.assertFalse(ev.descartado)


if __name__ == "__main__":
    unittest.main()
