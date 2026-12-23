"""Pruebas de la lógica pura (no necesitan FFmpeg)."""

import unittest

from cortador.nucleo import (
    calcular_tramos, construir_filtro, duracion_total, formatear_tiempo, leer_silencios,
)

SALIDA_FFMPEG = """\
[silencedetect @ 0000] silence_start: 2.0
[silencedetect @ 0000] silence_end: 3.0 | silence_duration: 1.0
[silencedetect @ 0000] silence_start: 5.0
[silencedetect @ 0000] silence_end: 6.0 | silence_duration: 1.0
[silencedetect @ 0000] silence_start: 8.0
"""


class PruebasLeerSilencios(unittest.TestCase):
    def test_lee_pares_y_silencio_final_sin_fin(self):
        self.assertEqual(leer_silencios(SALIDA_FFMPEG, 9.0),
                         [(2.0, 3.0), (5.0, 6.0), (8.0, 9.0)])

    def test_sin_silencios(self):
        self.assertEqual(leer_silencios("nada que ver\n", 10.0), [])

    def test_inicio_negativo_se_lleva_a_cero(self):
        texto = "silence_start: -0.01\nsilence_end: 1.5 | silence_duration: 1.5\n"
        self.assertEqual(leer_silencios(texto, 10.0), [(0.0, 1.5)])


class PruebasTramos(unittest.TestCase):
    def test_tramos_con_margen(self):
        tramos = calcular_tramos([(2.0, 3.0), (5.0, 6.0), (8.0, 9.0)], 9.0, margen=0.1)
        self.assertEqual(tramos, [(0.0, 2.1), (2.9, 5.1), (5.9, 8.1)])
        self.assertAlmostEqual(duracion_total(tramos), 6.5)

    def test_silencio_al_principio_se_corta_entero(self):
        tramos = calcular_tramos([(0.0, 1.0)], 4.0, margen=0.2)
        self.assertEqual(tramos, [(0.8, 4.0)])

    def test_sin_silencios_queda_todo(self):
        self.assertEqual(calcular_tramos([], 7.5), [(0.0, 7.5)])

    def test_silencio_mas_corto_que_dos_margenes_no_corta(self):
        self.assertEqual(calcular_tramos([(1.0, 1.2)], 3.0, margen=0.15), [(0.0, 3.0)])

    def test_todo_silencio_no_deja_nada(self):
        self.assertEqual(calcular_tramos([(0.0, 5.0)], 5.0), [])

    def test_descarta_ruiditos_cortos(self):
        tramos = calcular_tramos([(0.0, 2.0), (2.1, 5.0)], 5.0, margen=0.0, tramo_minimo=0.2)
        self.assertEqual(tramos, [])


class PruebasFiltro(unittest.TestCase):
    def test_filtro_video_y_audio(self):
        f = construir_filtro([(0.0, 2.1), (2.9, 5.1)])
        self.assertIn("[0:v]select='between(t,0.000,2.100)+between(t,2.900,5.100)'", f)
        self.assertIn("[0:a]aselect=", f)
        self.assertTrue(f.endswith("[a]"))

    def test_filtro_solo_audio(self):
        f = construir_filtro([(1.0, 2.0)], tiene_video=False)
        self.assertNotIn("[0:v]", f)

    def test_sin_tramos_avisa(self):
        with self.assertRaises(ValueError):
            construir_filtro([])


class PruebasTiempo(unittest.TestCase):
    def test_formatos(self):
        self.assertEqual(formatear_tiempo(65.25), "1:05.25")
        self.assertEqual(formatear_tiempo(3725.5), "1:02:05.5")
        self.assertEqual(formatear_tiempo(60), "1:00")
        self.assertEqual(formatear_tiempo(5), "0:05")


if __name__ == "__main__":
    unittest.main()
