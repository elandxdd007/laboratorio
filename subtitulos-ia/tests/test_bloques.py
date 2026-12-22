import unittest

from subtitulos.nucleo import Palabra, armar_bloques, a_srt, _tiempo_srt


def pal(textos, inicio=0.0, paso=0.3):
    out, t = [], inicio
    for x in textos:
        out.append(Palabra(x, t, t + paso - 0.05))
        t += paso
    return out


class TestBloques(unittest.TestCase):
    def test_corta_por_cantidad_de_palabras(self):
        b = armar_bloques(pal("uno dos tres cuatro cinco seis".split()), max_palabras=4)
        self.assertEqual([x.texto for x in b], ["uno dos tres cuatro", "cinco seis"])

    def test_corta_en_fin_de_frase(self):
        b = armar_bloques(pal(["Hola.", "¿Cómo", "estás?", "Bien"]), max_palabras=4)
        self.assertEqual([x.texto for x in b], ["Hola.", "¿Cómo estás?", "Bien"])

    def test_corta_en_pausa_larga(self):
        p = pal(["antes", "de"]) + pal(["la", "pausa"], inicio=3.0)
        b = armar_bloques(p, max_palabras=10)
        self.assertEqual([x.texto for x in b], ["antes de", "la pausa"])

    def test_corta_por_caracteres(self):
        b = armar_bloques(pal(["extraordinariamente", "complicadísimo", "sí"]), max_palabras=4, max_caracteres=28)
        self.assertEqual([x.texto for x in b], ["extraordinariamente", "complicadísimo sí"])

    def test_ignora_vacias_y_espacios(self):
        b = armar_bloques([Palabra(" hola", 0, 0.3), Palabra("  ", 0.3, 0.4), Palabra(" mundo", 0.4, 0.7)])
        self.assertEqual(b[0].texto, "hola mundo")

    def test_duracion_minima_sin_pisar(self):
        p = [Palabra("ya.", 0.0, 0.1), Palabra("listo", 0.25, 0.5)]
        b = armar_bloques(p, duracion_minima=0.4)
        self.assertAlmostEqual(b[0].fin, 0.25)  # no pisa al siguiente
        self.assertGreaterEqual(b[1].fin - b[1].inicio, 0.25)

    def test_formato_srt(self):
        self.assertEqual(_tiempo_srt(3723.456), "01:02:03,456")
        srt = a_srt(armar_bloques(pal(["hola", "mundo"])), mayusculas=True)
        self.assertTrue(srt.startswith("1\n00:00:00,000 --> 00:00:00,550\nHOLA MUNDO\n"))

    def test_lista_vacia(self):
        self.assertEqual(armar_bloques([]), [])
        self.assertEqual(a_srt([]), "")


if __name__ == "__main__":
    unittest.main()
