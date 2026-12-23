"""Prueba real con FFmpeg: genera archivos de ejemplo, los corta y mide el resultado.

Los ejemplos se crean en una carpeta temporal dentro de tests/: 9 segundos con este patrón
2 s de tono + 1 s de silencio (x3). Con margen 0.1 deben quedar 6.5 s.
Si FFmpeg no está instalado, estas pruebas se saltan.
"""

import io
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import cortar_silencios
from cortador.motor import ErrorCortador, buscar_programa, info_archivo

try:
    FFMPEG = buscar_programa("ffmpeg")
    buscar_programa("ffprobe")
except ErrorCortador:
    FFMPEG = None

TONO = "aevalsrc='if(lt(mod(t,3),2),0.5*sin(2*PI*440*t),0)':s=44100:d=9"


def generar_video(ruta):
    subprocess.run([FFMPEG, "-v", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:d=9",
                    "-f", "lavfi", "-i", TONO,
                    "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(ruta)], check=True)


def generar_audio(ruta):
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", TONO, str(ruta)],
                   check=True)


def correr(args, respuesta="n"):
    salida = io.StringIO()
    with redirect_stdout(salida):
        codigo = cortar_silencios.main(args, entrada_func=lambda _: respuesta)
    return codigo, salida.getvalue()


@unittest.skipIf(FFMPEG is None, "FFmpeg no está instalado")
class PruebaReal(unittest.TestCase):
    def setUp(self):
        # Los temporales quedan dentro de tests/ y se limpian solos.
        self._tmp = tempfile.TemporaryDirectory(prefix="_prueba_", dir=Path(__file__).parent)
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_video_queda_sin_pausas(self):
        entrada = self.dir / "ejemplo.mp4"
        generar_video(entrada)
        codigo, texto = correr([str(entrada), "--margen", "0.1"])
        self.assertEqual(codigo, 0, texto)
        salida = self.dir / "ejemplo_sin_silencios.mp4"
        self.assertTrue(salida.is_file())
        duracion, tiene_video, tiene_audio = info_archivo(salida)
        self.assertTrue(tiene_video and tiene_audio)
        self.assertAlmostEqual(duracion, 6.5, delta=0.25)
        self.assertIn("Pausas encontradas: 3", texto)
        # El original sigue intacto.
        self.assertAlmostEqual(info_archivo(entrada)[0], 9.0, delta=0.15)

    def test_audio_wav(self):
        entrada = self.dir / "voz.wav"
        generar_audio(entrada)
        codigo, texto = correr([str(entrada), "--margen", "0.1"])
        self.assertEqual(codigo, 0, texto)
        duracion, tiene_video, _ = info_archivo(self.dir / "voz_sin_silencios.wav")
        self.assertFalse(tiene_video)
        self.assertAlmostEqual(duracion, 6.5, delta=0.1)

    def test_solo_analizar_no_crea_nada(self):
        entrada = self.dir / "voz.wav"
        generar_audio(entrada)
        codigo, texto = correr([str(entrada), "--solo-analizar"])
        self.assertEqual(codigo, 0)
        self.assertIn("no se creó ningún archivo", texto)
        self.assertFalse((self.dir / "voz_sin_silencios.wav").exists())

    def test_pide_confirmacion_antes_de_pisar(self):
        entrada = self.dir / "voz.wav"
        generar_audio(entrada)
        existente = self.dir / "voz_sin_silencios.wav"
        existente.write_bytes(b"no me pises")
        codigo, texto = correr([str(entrada)], respuesta="n")
        self.assertEqual(codigo, 0)
        self.assertIn("Cancelado", texto)
        self.assertEqual(existente.read_bytes(), b"no me pises")
        # Con "s" sí lo reemplaza.
        codigo, _ = correr([str(entrada)], respuesta="s")
        self.assertEqual(codigo, 0)
        self.assertNotEqual(existente.read_bytes(), b"no me pises")

    def test_no_permite_salida_igual_a_entrada(self):
        entrada = self.dir / "voz.wav"
        generar_audio(entrada)
        codigo, texto = correr([str(entrada), "-o", str(entrada)])
        self.assertEqual(codigo, 2)
        self.assertIn("no puede ser el mismo", texto)


if __name__ == "__main__":
    unittest.main()
