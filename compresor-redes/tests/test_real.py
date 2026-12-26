"""Prueba real con FFmpeg: genera videos de ejemplo "pesados", los comprime y mide el resultado.

Los ejemplos se crean en una carpeta temporal dentro de tests/ y se borran solos al terminar:
imagen de prueba con ruido (para que pese) + tono, a bitrate alto. Si FFmpeg no está, se saltan.
"""

import io
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import a_redes
from compresor.motor import buscar_programa, info_video
from compresor.nucleo import BYTES_POR_MB, ErrorCompresor

try:
    FFMPEG = buscar_programa("ffmpeg")
    buscar_programa("ffprobe")
except ErrorCompresor:
    FFMPEG = None


def generar_video(ruta, tamano="640x360", segundos=6, fps=60, kbps=3000, con_audio=True):
    cmd = [FFMPEG, "-v", "error", "-y", "-f", "lavfi",
           "-i", f"testsrc2=size={tamano}:rate={fps}:d={segundos},noise=alls=40:allf=t"]
    if con_audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={segundos}"]
    cmd += ["-c:v", "libx264", "-preset", "ultrafast", "-b:v", f"{kbps}k", "-pix_fmt", "yuv420p"]
    if con_audio:
        cmd += ["-c:a", "aac", "-b:a", "128k", "-shortest"]
    cmd.append(str(ruta))
    subprocess.run(cmd, check=True)


def correr(args, respuesta="n"):
    salida = io.StringIO()
    with redirect_stdout(salida):
        codigo = a_redes.main(args, entrada_func=lambda _: respuesta)
    return codigo, salida.getvalue()


@unittest.skipIf(FFMPEG is None, "FFmpeg no está instalado")
class PruebaReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory(prefix="_prueba_", dir=Path(__file__).parent)
        cls.dir = Path(cls._tmp.name)
        cls.pesado = cls.dir / "pesado.mp4"
        generar_video(cls.pesado)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_clava_el_tamano_pedido(self):
        codigo, texto = correr([str(self.pesado), "--mb", "0.5", "--si"])
        self.assertEqual(codigo, 0, texto)
        salida = self.dir / "pesado_0.5mb.mp4"
        self.assertLessEqual(salida.stat().st_size, 0.5 * BYTES_POR_MB)
        info = info_video(salida)
        self.assertEqual((info["codec"], info["codec_audio"]), ("h264", "aac"))
        self.assertAlmostEqual(info["duracion"], 6.0, delta=0.2)
        self.assertAlmostEqual(info["fps"], 30, delta=0.5)  # bajó de 60 a 30
        self.assertIn("menos)", texto)

    def test_whatsapp_por_defecto(self):
        entrada = self.dir / "grande.mp4"
        generar_video(entrada, tamano="1920x1080", segundos=3, fps=30, kbps=8000)
        codigo, texto = correr([str(entrada), "--rapido", "--si"])
        self.assertEqual(codigo, 0, texto)
        info = info_video(self.dir / "grande_whatsapp.mp4")
        self.assertEqual((info["ancho"], info["alto"]), (1280, 720))
        self.assertLess(info["tamano_bytes"], entrada.stat().st_size)

    def test_instagram_mantiene_60fps(self):
        codigo, texto = correr([str(self.pesado), "--para", "instagram", "--rapido", "--si"])
        self.assertEqual(codigo, 0, texto)
        info = info_video(self.dir / "pesado_instagram.mp4")
        self.assertAlmostEqual(info["fps"], 60, delta=0.5)
        self.assertEqual((info["ancho"], info["alto"]), (640, 360))

    def test_vertical_sigue_vertical(self):
        entrada = self.dir / "parado.mp4"
        generar_video(entrada, tamano="360x640", segundos=4, fps=30)
        codigo, texto = correr([str(entrada), "--mb", "0.4", "--si"])
        self.assertEqual(codigo, 0, texto)
        info = info_video(self.dir / "parado_0.4mb.mp4")
        self.assertGreater(info["alto"], info["ancho"])
        self.assertLessEqual(info["tamano_bytes"], 0.4 * BYTES_POR_MB)

    def test_sin_audio(self):
        entrada = self.dir / "mudo.mp4"
        generar_video(entrada, segundos=4, con_audio=False)
        codigo, texto = correr([str(entrada), "--mb", "0.3", "--si"])
        self.assertEqual(codigo, 0, texto)
        info = info_video(self.dir / "mudo_0.3mb.mp4")
        self.assertFalse(info["tiene_audio"])
        self.assertLessEqual(info["tamano_bytes"], 0.3 * BYTES_POR_MB)

    def test_original_intacto(self):
        antes = self.pesado.read_bytes()
        correr([str(self.pesado), "--mb", "0.6", "-o", str(self.dir / "otra.mp4"), "--si"])
        self.assertEqual(self.pesado.read_bytes(), antes)

    def test_ya_cumple_no_hace_nada(self):
        entrada = self.dir / "liviano.mp4"
        generar_video(entrada, segundos=2, fps=30, kbps=300)
        codigo, texto = correr([str(entrada)])
        self.assertEqual(codigo, 0)
        self.assertIn("ya sirve tal cual", texto)
        self.assertFalse((self.dir / "liviano_whatsapp.mp4").exists())

    def test_imposible_no_crea_nada(self):
        codigo, texto = correr([str(self.pesado), "--mb", "0.01", "--si"])
        self.assertEqual(codigo, 1)
        self.assertIn("no entra", texto)
        self.assertFalse((self.dir / "pesado_0.01mb.mp4").exists())

    def test_solo_analizar_no_crea_nada(self):
        salida = self.dir / "analisis.mp4"
        codigo, texto = correr([str(self.pesado), "--solo-analizar", "-o", str(salida)])
        self.assertEqual(codigo, 0)
        self.assertIn("no se creó ningún archivo", texto)
        self.assertIn("640x360", texto)
        self.assertFalse(salida.exists())

    def test_pide_confirmacion_antes_de_pisar(self):
        existente = self.dir / "existente.mp4"
        existente.write_bytes(b"no me pises")
        args = [str(self.pesado), "--mb", "0.5", "--rapido", "-o", str(existente)]
        codigo, texto = correr(args, respuesta="n")
        self.assertEqual(codigo, 0)
        self.assertIn("Cancelado", texto)
        self.assertEqual(existente.read_bytes(), b"no me pises")
        codigo, _ = correr(args, respuesta="s")
        self.assertEqual(codigo, 0)
        self.assertEqual(info_video(existente)["codec"], "h264")
        self.assertFalse((self.dir / "existente.parcial.mp4").exists())

    def test_no_permite_salida_igual_a_entrada(self):
        codigo, texto = correr([str(self.pesado), "-o", str(self.pesado)])
        self.assertEqual(codigo, 2)
        self.assertIn("no puede ser el mismo", texto)


if __name__ == "__main__":
    unittest.main()
