import unittest

from cazacarros.puntaje import comp_distancia, comp_ganancia, comp_precio_mercado, puntuar
from tests.ayuda_nucleo import config_prueba

CFG = config_prueba()


def p(**kw):
    base = dict(ganancia=1600.0, precio=1500.0, valor_reventa=4000.0, fallas=[], senales_positivas=["a", "b"],
                senales_riesgo=[], distancia_millas=10.0, config=CFG, modelo_facil=True)
    base.update(kw)
    return puntuar(**base)


class TestPuntaje(unittest.TestCase):
    def test_rango_y_desglose(self):
        puntos, desglose = p()
        self.assertTrue(0 <= puntos <= 100)
        self.assertEqual(set(desglose), {"ganancia", "precio_mercado", "facilidad", "riesgo", "distancia"})
        self.assertAlmostEqual(sum(desglose.values()), puntos, delta=1)

    def test_oportunidad_ideal_cerca_de_100(self):
        self.assertGreaterEqual(p(senales_positivas=list("abcdef"))[0], 95)

    def test_descartado_es_cero(self):
        self.assertEqual(p(descartado=True)[0], 0)

    def test_tope_si_no_llega_a_la_ganancia_minima(self):
        puntos, desglose = p(ganancia=700.0, precio=1000.0, valor_reventa=2600.0)
        self.assertLessEqual(puntos, CFG["tope_puntaje_bajo_minimo"])
        self.assertLess(puntos, CFG["puntaje_alerta_min"])
        self.assertLessEqual(p(ganancia=None, valor_reventa=None)[0], 50)

    def test_tope_por_pocos_comparables(self):
        alto = p(senales_positivas=list("abcdef"))[0]
        self.assertGreater(alto, 69)
        puntos, desglose = p(senales_positivas=list("abcdef"), n_comparables=2)
        self.assertEqual(puntos, 69)
        self.assertEqual(desglose["tope"], 69)
        self.assertEqual(p(senales_positivas=list("abcdef"), n_comparables=3)[0], alto)
        self.assertEqual(p(senales_positivas=list("abcdef"), n_comparables=None)[0], alto)
        self.assertLessEqual(p(n_comparables=1, config=config_prueba(tope_puntaje_pocos_comparables=60))[0], 60)
        self.assertLess(p(ganancia=500.0, n_comparables=1)[0], 51)   # el tope más bajo gana

    def test_monotonia(self):
        self.assertGreater(p(ganancia=1600)[0], p(ganancia=900)[0])
        self.assertGreater(p(distancia_millas=5)[0], p(distancia_millas=45)[0])
        self.assertGreater(p()[0], p(senales_riesgo=["Golpes", "Humo"])[0])
        self.assertGreater(p()[0], p(fallas=[{"dificultad": 5, "grave": False}])[0])
        self.assertGreater(p(fallas=[{"dificultad": 2, "grave": False}])[0],
                           p(fallas=[{"dificultad": 2, "grave": True}])[0])
        self.assertGreater(p()[0], p(modelo_facil=False)[0])

    def test_riesgo_leve_pesa_menos(self):
        self.assertGreater(p(senales_riesgo=["Sin VIN: pedirlo"])[0], p(senales_riesgo=["Golpes, óxido"])[0])

    def test_componentes(self):
        self.assertEqual(comp_ganancia(-100, 800), 0)
        self.assertEqual(comp_ganancia(1600, 800), 1)
        self.assertAlmostEqual(comp_ganancia(800, 800), 0.5)
        self.assertEqual(comp_precio_mercado(1600, 4000), 1)
        self.assertEqual(comp_precio_mercado(4000, 4000), 0)
        self.assertEqual(comp_precio_mercado(1500, None), 0)
        self.assertEqual(comp_distancia(None, 50), 0.5)
        self.assertEqual(comp_distancia(60, 50), 0)

    def test_pesos_configurables(self):
        solo_distancia = config_prueba(pesos_puntaje={"ganancia": 0, "precio_mercado": 0, "facilidad": 0, "riesgo": 0,
                                                      "distancia": 1})
        self.assertEqual(p(config=solo_distancia, distancia_millas=5)[0], 100)


if __name__ == "__main__":
    unittest.main()
