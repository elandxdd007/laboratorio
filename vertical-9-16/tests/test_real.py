"""Prueba real con FFmpeg: genera videos de ejemplo, los pasa a vertical y mide el resultado.

Los ejemplos se crean en una carpeta temporal dentro de tests/ y se borran solos al terminar:
un video horizontal de 640x360 y 3 s (imagen de prueba + tono), otro sin audio y otro ya vertical.
Para que sea rápido, la salida de prueba es 360x640.
Si FFmpeg no está instalado, estas pruebas se saltan.
"""

import io
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import a_vertical
from vertical.motor import buscar_programa, info_video
from vertical.nucleo import ErrorVertical

try:
    FFMPEG = buscar_programa("ffmpeg")
    buscar_programa("ffprobe")
except ErrorVertical:
    FFMPEG = None


def generar_video(ruta, tamano="640x360", con_audio=True):
    cmd = [FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size={tamano}:rate=25:d=3"]
    if con_audio:
        cmd += ["-f", "lavfi", "-i", "sine=frequency=440:duration=3"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p"]
    if con_audio:
        cmd += ["-c:a", "aac", "-shortest"]
    cmd.append(str(ruta))
    subprocess.run(cmd, check=True)


def brillo_franja(ruta, y, alto=20):
    """Brillo promedio (0-255) de una franja horizontal del cuadro en el segundo 1."""
    r = subprocess.run([FFMPEG, "-v", "error", "-ss", "1", "-i", str(ruta), "-frames:v", "1",
                        "-vf", f"crop=iw:{alto}:0:{y}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                       capture_output=True, check=True)
    return sum(r.stdout) / len(r.stdout)


def correr(args, respuesta="n"):
    salida = io.StringIO()
    with redirect_stdout(salida):
        codigo = a_vertical.main(args, entrada_func=lambda _: respuesta)
    return codigo, salida.getvalue()


@unittest.skipIf(FFMPEG is None, "FFmpeg no está instalado")
class PruebaReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Los temporales quedan dentro de tests/ y se limpian solos.
        cls._tmp = tempfile.TemporaryDirectory(prefix="_prueba_", dir=Path(__file__).parent)
        cls.dir = Path(cls._tmp.name)
        cls.horizontal = cls.dir / "horizontal.mp4"
        generar_video(cls.horizontal)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def convertir(self, modo, nombre):
        salida = self.dir / nombre
        codigo, texto = correr([str(self.horizontal), "--modo", modo, "--tamano", "360x640",
                                "-o", str(salida), "--si"])
        self.assertEqual(codigo, 0, texto)
        info = info_video(salida)
        self.assertEqual((info["ancho"], info["alto"]), (360, 640))
        self.assertTrue(info["tiene_audio"])
        self.assertAlmostEqual(info["duracion"], 3.0, delta=0.15)
        return salida

    def test_modo_desenfocado(self):
        salida = self.convertir("desenfocado", "desenfocado.mp4")
        # Arriba hay fondo desenfocado (no negro) y al medio el video.
        self.assertGreater(brillo_franja(salida, 0), 30)
        self.assertGreater(brillo_franja(salida, 310), 30)

    def test_modo_negro(self):
        salida = self.convertir("negro", "negro.mp4")
        # Arriba hay franja negra (en video, el negro es ~16) y al medio el video.
        self.assertLess(brillo_franja(salida, 0), 22)
        self.assertGreater(brillo_franja(salida, 310), 30)

    def test_modo_recorte(self):
        salida = self.convertir("recorte", "recorte.mp4")
        self.assertGreater(brillo_franja(salida, 0), 30)

    def test_original_intacto(self):
        antes = self.horizontal.read_bytes()
        self.convertir("negro", "otra.mp4")
        self.assertEqual(self.horizontal.read_bytes(), antes)

    def test_salida_por_defecto(self):
        codigo, texto = correr([str(self.horizontal), "--tamano", "540", "--si"])
        self.assertEqual(codigo, 0, texto)
        info = info_video(self.dir / "horizontal_vertical.mp4")
        self.assertEqual((info["ancho"], info["alto"]), (540, 960))

    def test_video_sin_audio(self):
        entrada = self.dir / "mudo.mp4"
        generar_video(entrada, con_audio=False)
        codigo, texto = correr([str(entrada), "--tamano", "360x640", "--si"])
        self.assertEqual(codigo, 0, texto)
        info = info_video(self.dir / "mudo_vertical.mp4")
        self.assertFalse(info["tiene_audio"])
        self.assertEqual((info["ancho"], info["alto"]), (360, 640))

    def test_ya_vertical_no_hace_nada(self):
        entrada = self.dir / "parado.mp4"
        generar_video(entrada, tamano="360x640")
        codigo, texto = correr([str(entrada)])
        self.assertEqual(codigo, 0)
        self.assertIn("ya es vertical", texto)
        self.assertFalse((self.dir / "parado_vertical.mp4").exists())

    def test_solo_analizar_no_crea_nada(self):
        salida = self.dir / "analisis.mp4"
        codigo, texto = correr([str(self.horizontal), "--solo-analizar", "-o", str(salida)])
        self.assertEqual(codigo, 0)
        self.assertIn("no se creó ningún archivo", texto)
        self.assertIn("640x360 (horizontal)", texto)
        self.assertFalse(salida.exists())

    def test_pide_confirmacion_antes_de_pisar(self):
        existente = self.dir / "existente.mp4"
        existente.write_bytes(b"no me pises")
        args = [str(self.horizontal), "--tamano", "360x640", "-o", str(existente)]
        codigo, texto = correr(args, respuesta="n")
        self.assertEqual(codigo, 0)
        self.assertIn("Cancelado", texto)
        self.assertEqual(existente.read_bytes(), b"no me pises")
        # Con "s" sí lo reemplaza.
        codigo, _ = correr(args, respuesta="s")
        self.assertEqual(codigo, 0)
        self.assertEqual(info_video(existente)["alto"], 640)

    def test_no_permite_salida_igual_a_entrada(self):
        codigo, texto = correr([str(self.horizontal), "-o", str(self.horizontal)])
        self.assertEqual(codigo, 2)
        self.assertIn("no puede ser el mismo", texto)


if __name__ == "__main__":
    unittest.main()
