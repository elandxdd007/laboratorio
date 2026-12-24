"""Pruebas de la lógica pura (no necesitan FFmpeg)."""

import unittest

import a_vertical
from vertical.nucleo import (ErrorVertical, construir_filtro, cubrir, encuadre, es_vertical,
                             formatear_tiempo, leer_tamano, medidas_visibles)


class PruebaTamano(unittest.TestCase):
    def test_formato_normal(self):
        self.assertEqual(leer_tamano("1080x1920"), (1080, 1920))
        self.assertEqual(leer_tamano(" 720X1280 "), (720, 1280))

    def test_atajos(self):
        self.assertEqual(leer_tamano("1080"), (1080, 1920))
        self.assertEqual(leer_tamano("720"), (720, 1280))
        self.assertEqual(leer_tamano("540"), (540, 960))

    def test_errores(self):
        for malo in ("hola", "1080x", "1081x1920", "1920x1080", "0x100", "1080x1920x3"):
            with self.subTest(malo=malo), self.assertRaises(ErrorVertical):
                leer_tamano(malo)


class PruebaMedidas(unittest.TestCase):
    def test_sin_rotacion(self):
        self.assertEqual(medidas_visibles({"width": 1920, "height": 1080}), (1920, 1080))

    def test_rotacion_de_celular(self):
        s = {"width": 1920, "height": 1080, "side_data_list": [{"rotation": -90}]}
        self.assertEqual(medidas_visibles(s), (1080, 1920))
        s = {"width": 1920, "height": 1080, "tags": {"rotate": "90"}}
        self.assertEqual(medidas_visibles(s), (1080, 1920))
        s = {"width": 1920, "height": 1080, "side_data_list": [{"rotation": 180}]}
        self.assertEqual(medidas_visibles(s), (1920, 1080))

    def test_pixeles_no_cuadrados(self):
        s = {"width": 1440, "height": 1080, "sample_aspect_ratio": "4:3"}
        self.assertEqual(medidas_visibles(s), (1920, 1080))

    def test_sin_tamano(self):
        with self.assertRaises(ErrorVertical):
            medidas_visibles({})

    def test_es_vertical(self):
        self.assertTrue(es_vertical(1080, 1920))
        self.assertTrue(es_vertical(720, 1280))
        self.assertFalse(es_vertical(1920, 1080))
        self.assertFalse(es_vertical(1080, 1080))
        self.assertFalse(es_vertical(1080, 1350))  # 4:5 de Instagram: todavía no es 9:16


class PruebaEncuadre(unittest.TestCase):
    def test_16_9(self):
        self.assertEqual(encuadre(1920, 1080, 1080, 1920), (1080, 606, 0, 656))

    def test_4_3(self):
        self.assertEqual(encuadre(1440, 1080, 1080, 1920), (1080, 810, 0, 554))

    def test_cuadrado(self):
        self.assertEqual(encuadre(1080, 1080, 1080, 1920), (1080, 1080, 0, 420))

    def test_todo_par(self):
        for w, h in ((1918, 1078), (853, 480), (1280, 534), (3840, 1608)):
            for valor in encuadre(w, h, 1080, 1920):
                self.assertEqual(valor % 2, 0, (w, h))

    def test_cubrir(self):
        self.assertEqual(cubrir(1920, 1080, 1080, 1920), (3414, 1920))
        self.assertEqual(cubrir(640, 360, 360, 640), (1138, 640))
        cw, ch = cubrir(1280, 534, 1080, 1920)
        self.assertGreaterEqual(cw, 1080)
        self.assertGreaterEqual(ch, 1920)


class PruebaFiltro(unittest.TestCase):
    def test_desenfocado(self):
        f = construir_filtro("desenfocado", 1920, 1080, 1080, 1920, desenfoque=20, oscurecer=0.1)
        self.assertIn("split=2", f)
        self.assertIn("gblur=sigma=20", f)
        self.assertIn("eq=brightness=-0.10", f)
        self.assertIn("scale=1080:606", f)
        self.assertIn("overlay=0:656", f)
        self.assertTrue(f.endswith("[v]"))

    def test_negro(self):
        f = construir_filtro("negro", 1920, 1080, 1080, 1920)
        self.assertIn("pad=1080:1920:0:656:black", f)
        self.assertNotIn("gblur", f)

    def test_recorte(self):
        f = construir_filtro("recorte", 1920, 1080, 1080, 1920)
        self.assertIn("scale=3414:1920", f)
        self.assertIn("crop=1080:1920", f)

    def test_valores_invalidos(self):
        with self.assertRaises(ErrorVertical):
            construir_filtro("raro", 1920, 1080, 1080, 1920)
        with self.assertRaises(ErrorVertical):
            construir_filtro("desenfocado", 1920, 1080, 1080, 1920, desenfoque=0)
        with self.assertRaises(ErrorVertical):
            construir_filtro("desenfocado", 1920, 1080, 1080, 1920, oscurecer=0.9)


class PruebaVarios(unittest.TestCase):
    def test_formatear_tiempo(self):
        self.assertEqual(formatear_tiempo(9), "0:09")
        self.assertEqual(formatear_tiempo(75.4), "1:15")
        self.assertEqual(formatear_tiempo(3725), "1:02:05")

    def test_ruta_salida(self):
        from pathlib import Path
        self.assertEqual(a_vertical.ruta_salida(Path("C:/v/clase.mov")).name, "clase_vertical.mp4")
        self.assertEqual(a_vertical.ruta_salida(Path("x.mp4"), "y.mp4"), Path("y.mp4"))

    def test_plan_dice_cuanto_se_pierde(self):
        lineas = a_vertical.describir_plan("recorte", 1920, 1080, 1080, 1920)
        self.assertIn("68%", " ".join(lineas))
        lineas = a_vertical.describir_plan("negro", 1920, 1080, 1080, 1920)
        self.assertIn("1080x606", " ".join(lineas))


if __name__ == "__main__":
    unittest.main()
