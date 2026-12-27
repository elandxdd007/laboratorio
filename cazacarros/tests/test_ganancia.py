import unittest

from cazacarros.ganancia import calcular, precio_maximo, tarifa_subasta
from cazacarros.valor import confianza, valor_reventa
from tests.ayuda_nucleo import config_prueba

CFG = config_prueba()


class TestValor(unittest.TestCase):
    def test_mediana(self):
        self.assertEqual(valor_reventa([3000, 4000, 5000]), (4000.0, 3))
        self.assertEqual(valor_reventa([3000, 4000, 5000, 6000]), (4500.0, 4))

    def test_sin_datos_y_minimo(self):
        self.assertEqual(valor_reventa([]), (None, 0))
        self.assertEqual(valor_reventa(None), (None, 0))
        self.assertEqual(valor_reventa([4000, 4200], minimo=3), (None, 2))
        self.assertEqual(valor_reventa([4000, 4200]), (4100.0, 2))

    def test_limpia_relleno_y_absurdos(self):
        v, n = valor_reventa([1, 123, 4000, 4100, 3900, 4200, 99999, None, "x"])
        self.assertEqual((v, n), (4050.0, 4))

    def test_confianza(self):
        self.assertEqual(confianza(0), "sin datos")
        self.assertEqual(confianza(2), "baja")
        self.assertEqual(confianza(4), "media")
        self.assertEqual(confianza(10), "alta")


class TestGanancia(unittest.TestCase):
    def test_valores_de_texas_en_config(self):
        self.assertEqual(CFG["titulo_registro"], 128.0)      # docs/valores_texas.toml
        self.assertTrue(CFG["usar_valor_presuntivo"])
        self.assertEqual(tarifa_subasta(1000, CFG, "copart"), 1000 * 0.15 + 258)
        self.assertEqual(tarifa_subasta(1000, CFG, "govdeals"), 150.0)
        self.assertEqual(tarifa_subasta(1000, CFG, "desconocida"), 1000 * 0.15 + 258)

    def test_formula_particular(self):
        cfg = config_prueba(titulo_registro=150.0, usar_valor_presuntivo=False)
        g, c = calcular(4000, 1600, 200, cfg, es_subasta=False)
        self.assertEqual(c, {"impuesto": 100.0, "titulo_registro": 150.0, "tarifas_subasta": 0.0})
        self.assertEqual(g, 4000 - 1600 - 200 - 100 - 150)

    def test_formula_subasta(self):
        cfg = config_prueba(titulo_registro=150.0, usar_valor_presuntivo=False,
                            tarifas_subasta={"tramos": [[1000, 300.0], [2000, 400.0]], "porcentaje_sobre_tope": 0.2,
                                             "fijo": 100.0})
        g, c = calcular(4000, 1600, 200, cfg, es_subasta=True)
        self.assertEqual(c["tarifas_subasta"], 500.0)
        self.assertEqual(g, 4000 - 1600 - 200 - 100 - 150 - 500)
        self.assertEqual(tarifa_subasta(800, cfg), 400.0)
        self.assertEqual(tarifa_subasta(3000, cfg), 3000 * 0.2 + 100)

    def test_sin_valor_o_precio(self):
        g, c = calcular(None, 1500, 100, CFG)
        self.assertIsNone(g)
        self.assertGreater(c["impuesto"], 0)
        g, _ = calcular(4000, None, 100, CFG)
        self.assertIsNone(g)

    def test_valor_presuntivo(self):
        cfg = config_prueba(usar_valor_presuntivo=True)
        _, c = calcular(4000, 1000, 0, cfg, valor_presuntivo=3000)
        self.assertEqual(c["impuesto"], round(3000 * 0.8 * 0.0625, 2))
        _, c = calcular(4000, 1000, 0, config_prueba(usar_valor_presuntivo=False), valor_presuntivo=3000)
        self.assertEqual(c["impuesto"], 62.5)                       # apagado: sobre el precio
        _, c = calcular(4000, 2900, 0, cfg, valor_presuntivo=3000)
        self.assertEqual(c["impuesto"], round(2900 * 0.0625, 2))    # el precio ya es mayor que el 80 %

    def test_factor_reventa(self):
        g1, _ = calcular(4000, 1500, 0, config_prueba(factor_reventa=1.0))
        g2, _ = calcular(4000, 1500, 0, config_prueba(factor_reventa=0.9))
        self.assertAlmostEqual(g1 - g2, 400.0)

    def test_precio_maximo_deja_la_ganancia_minima(self):
        for subasta, spv in ((False, None), (True, None), (False, 4500)):
            p = precio_maximo(4500, 150, CFG, es_subasta=subasta, valor_presuntivo=spv)
            g, _ = calcular(4500, p, 150, CFG, es_subasta=subasta, valor_presuntivo=spv)
            self.assertAlmostEqual(g, CFG["ganancia_min"], delta=1.0)
        self.assertEqual(precio_maximo(500, 300, CFG), 0.0)


if __name__ == "__main__":
    unittest.main()
