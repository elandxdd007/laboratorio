import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from cazacarros import config as cfgmod
from cazacarros.modelos import Evaluacion, anuncio_desde_dict, evaluacion_desde_dict
from tests.ayuda_nucleo import anuncio, config_prueba


class TestModelos(unittest.TestCase):
    def test_clave(self):
        self.assertEqual(anuncio(id_fuente="abc").clave, "prueba:abc")

    def test_desde_dict_ignora_desconocidos_y_completa(self):
        a = anuncio_desde_dict({"fuente": "ebay", "id_fuente": "9", "titulo": "t", "texto": "x", "raro": 1})
        self.assertEqual(a.clave, "ebay:9")
        self.assertIsNone(a.precio)
        self.assertEqual(a.fotos, [])
        self.assertEqual(a.datos_extra, {})

    def test_ida_y_vuelta(self):
        a = anuncio(texto="hola", precio=1000)
        self.assertEqual(anuncio_desde_dict(a.a_dict()), a)
        ev = Evaluacion("k", False, [], [], [], [], 0.0, None, 0, {}, None, 0, {}, None, "", [])
        self.assertEqual(evaluacion_desde_dict(ev.a_dict()), ev)


class TestConfig(unittest.TestCase):
    def test_parametros_del_ejemplo(self):
        c = config_prueba()
        self.assertEqual(c["zip"], "77001")
        self.assertEqual(c["radio_millas"], 50)
        self.assertEqual(c["precio_max"], 2500)
        self.assertEqual(c["reparacion_max"], 600)
        self.assertEqual(c["ganancia_min"], 800)
        self.assertEqual(c["carrocerias"], ["sedan", "cupe", "hatchback"])
        self.assertTrue(c["descartar_motor_transmision"])
        self.assertAlmostEqual(c["impuesto_tx"], 0.0625)
        for clave in ("titulo_registro", "tarifas_subasta", "pesos_puntaje", "puntaje_alerta_min", "db",
                      "tabla_fallas"):
            self.assertIn(clave, c)
        self.assertTrue(Path(c["tabla_fallas"]).is_file())
        self.assertEqual(c["retencion"], {"predeterminada": "completo", "marketcheck": "solo_evaluacion",
                                          "ebay": "6h"})

    def test_toml_propio_y_defaults(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.toml"
            p.write_text('zip = "77450"\nprecio_max = 3000\n[pesos_puntaje]\nganancia = 50\n', encoding="utf-8")
            c = cfgmod.cargar_config(str(p))
        self.assertEqual(c["zip"], "77450")
        self.assertEqual(c["precio_max"], 3000)
        self.assertEqual(c["pesos_puntaje"]["ganancia"], 50)
        self.assertEqual(c["pesos_puntaje"]["distancia"], 10)   # completado con default
        self.assertEqual(c["ganancia_min"], 800)

    def test_archivo_inexistente(self):
        with self.assertRaises(FileNotFoundError):
            cfgmod.cargar_config("/no/existe/config.toml")

    def test_secretos_env_y_archivo(self):
        with tempfile.TemporaryDirectory() as d:
            env = Path(d) / ".env"
            env.write_text('# comentario\nMARKETCHECK_API_KEY="clave-archivo"\nOTRA=nada\n'
                           "export TELEGRAM_CHAT_ID=123\n", encoding="utf-8")
            limpio = {k: v for k, v in os.environ.items() if k not in cfgmod.NOMBRES_SECRETOS}
            limpio["DISCORD_WEBHOOK_URL"] = "https://ejemplo.invalid/hook"
            limpio["TELEGRAM_CHAT_ID"] = "999"
            with mock.patch.dict(os.environ, limpio, clear=True):
                salida = io.StringIO()
                with redirect_stdout(salida):
                    s = cfgmod.cargar_secretos(str(env))
        self.assertEqual(salida.getvalue(), "")              # nunca imprime
        self.assertEqual(s["MARKETCHECK_API_KEY"], "clave-archivo")
        self.assertEqual(s["DISCORD_WEBHOOK_URL"], "https://ejemplo.invalid/hook")
        self.assertEqual(s["TELEGRAM_CHAT_ID"], "999")      # el entorno gana
        self.assertNotIn("OTRA", s)
        resumen = cfgmod.resumen_secretos(s)
        self.assertTrue(resumen["MARKETCHECK_API_KEY"])
        self.assertFalse(resumen["EBAY_CLIENT_ID"])
        self.assertNotIn("clave-archivo", str(resumen))


if __name__ == "__main__":
    unittest.main()
