"""Pruebas de la lógica (sin FFmpeg): perfiles, bitrate, escalado y "ya cumple"."""

import unittest

from compresor.nucleo import (BYTES_POR_MB, MARGEN, ErrorCompresor, escalar, formatear_tiempo,
                              kbps_para_tamano, leer_fps, lado_corto_para, medidas_visibles, par,
                              perfil, planificar, techo_para, ya_cumple)


def info(**cambios):
    base = {"ancho": 1920, "alto": 1080, "duracion": 60.0, "fps": 30.0, "codec": "h264",
            "codec_audio": "aac", "tiene_audio": True, "tamano_bytes": 150 * BYTES_POR_MB,
            "video_kbps": 20000}
    base.update(cambios)
    return base


class PruebaPerfiles(unittest.TestCase):
    def test_perfiles_existen(self):
        self.assertEqual(perfil("whatsapp")["max_corto"], 720)
        self.assertEqual(perfil("discord")["max_mb"], 20)
        self.assertIsNone(perfil("instagram")["max_mb"])

    def test_mb_a_medida(self):
        self.assertEqual(perfil("discord", 8)["max_mb"], 8)

    def test_perfil_no_se_modifica_al_original(self):
        perfil("discord", 3)
        self.assertEqual(perfil("discord")["max_mb"], 20)

    def test_errores(self):
        with self.assertRaises(ErrorCompresor):
            perfil("tiktok")
        with self.assertRaises(ErrorCompresor):
            perfil("discord", 0)


class PruebaCalculos(unittest.TestCase):
    def test_leer_fps(self):
        self.assertAlmostEqual(leer_fps("30000/1001"), 29.97, places=2)
        self.assertEqual(leer_fps("60/1"), 60.0)
        self.assertEqual(leer_fps("0/0"), 0.0)
        self.assertEqual(leer_fps("basura"), 0.0)

    def test_par(self):
        self.assertEqual(par(719), 720)
        self.assertEqual(par(405), 404)
        self.assertEqual(par(1), 2)

    def test_escalar_horizontal_y_vertical(self):
        self.assertEqual(escalar(1920, 1080, 720), (1280, 720))
        self.assertEqual(escalar(1080, 1920, 720), (720, 1280))

    def test_escalar_nunca_agranda(self):
        self.assertEqual(escalar(640, 360, 1080), (640, 360))

    def test_kbps_para_tamano(self):
        # 10 MB en 80 s -> 1000 kbps sin margen
        self.assertAlmostEqual(kbps_para_tamano(10, 80), 1000 * MARGEN)
        with self.assertRaises(ErrorCompresor):
            kbps_para_tamano(10, 0)

    def test_escalera_y_techo(self):
        self.assertEqual(lado_corto_para(5000), 1080)
        self.assertEqual(lado_corto_para(1500), 720)
        self.assertEqual(lado_corto_para(600), 480)
        self.assertEqual(lado_corto_para(200), 240)
        self.assertEqual(techo_para(720), 2500)
        self.assertEqual(techo_para(600), 2500)
        self.assertEqual(techo_para(2160), 5000)

    def test_medidas_rotacion_y_sar(self):
        self.assertEqual(medidas_visibles({"width": 1920, "height": 1080,
                                           "side_data_list": [{"rotation": -90}]}), (1080, 1920))
        self.assertEqual(medidas_visibles({"width": 1440, "height": 1080,
                                           "sample_aspect_ratio": "4:3"}), (1920, 1080))
        with self.assertRaises(ErrorCompresor):
            medidas_visibles({"width": 0, "height": 0})

    def test_formatear_tiempo(self):
        self.assertEqual(formatear_tiempo(75), "1:15")
        self.assertEqual(formatear_tiempo(3725), "1:02:05")


class PruebaPlan(unittest.TestCase):
    def test_whatsapp_720p_y_techo(self):
        plan = planificar(info(), perfil("whatsapp"))
        self.assertEqual((plan["ancho"], plan["alto"]), (1280, 720))
        self.assertEqual(plan["video_kbps"], 2500)  # 64 MB sobra para 60 s: manda el techo
        self.assertEqual(plan["audio_kbps"], 128)
        self.assertIsNone(plan["fps"])

    def test_discord_clava_el_tamano(self):
        p = perfil("discord")
        plan = planificar(info(duracion=120), p)
        self.assertLessEqual(plan["estimado_mb"], p["max_mb"] * MARGEN + 0.01)
        self.assertEqual(min(plan["ancho"], plan["alto"]), 720)  # ~1125 kbps de video -> 720p

    def test_baja_resolucion_si_hay_poco_lugar(self):
        plan = planificar(info(duracion=300), perfil("discord"))
        self.assertLessEqual(min(plan["ancho"], plan["alto"]), 480)
        self.assertEqual(plan["audio_kbps"], 64)

    def test_imposible_avisa(self):
        with self.assertRaises(ErrorCompresor) as ctx:
            planificar(info(duracion=3600), perfil("discord", 5))
        self.assertIn("no entra", str(ctx.exception))

    def test_baja_fps(self):
        self.assertEqual(planificar(info(fps=60), perfil("whatsapp"))["fps"], 30)
        self.assertIsNone(planificar(info(fps=60), perfil("instagram"))["fps"])

    def test_no_supera_bitrate_original(self):
        plan = planificar(info(video_kbps=800), perfil("instagram"))
        self.assertEqual(plan["video_kbps"], 800)

    def test_sin_audio(self):
        plan = planificar(info(tiene_audio=False, codec_audio=None), perfil("discord"))
        self.assertEqual(plan["audio_kbps"], 0)


class PruebaYaCumple(unittest.TestCase):
    def test_chico_y_compatible(self):
        i = info(ancho=1280, alto=720, tamano_bytes=5 * BYTES_POR_MB, video_kbps=600)
        self.assertTrue(ya_cumple(i, perfil("whatsapp")))
        self.assertTrue(ya_cumple(i, perfil("discord")))

    def test_pesado_o_grande_o_otro_codec(self):
        self.assertFalse(ya_cumple(info(), perfil("discord")))
        self.assertFalse(ya_cumple(info(tamano_bytes=1), perfil("whatsapp")))  # 1080p > 720
        self.assertFalse(ya_cumple(info(codec="hevc", ancho=1280, alto=720, tamano_bytes=1),
                                   perfil("whatsapp")))
        self.assertFalse(ya_cumple(info(ancho=1280, alto=720, tamano_bytes=1, fps=60),
                                   perfil("whatsapp")))


if __name__ == "__main__":
    unittest.main()
