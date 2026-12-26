import json
import threading
import unittest
import urllib.request

from panel.datos import Recolector, avisos, bytes_legibles, duracion_legible, leer_gpu_nvidia, nivel


class TestFormatos(unittest.TestCase):
    def test_bytes(self):
        self.assertEqual(bytes_legibles(512), "512 B")
        self.assertEqual(bytes_legibles(1536), "1,5 KB")
        self.assertEqual(bytes_legibles(3 * 1024 ** 3), "3,0 GB")

    def test_duracion(self):
        self.assertEqual(duracion_legible(59), "0 min")
        self.assertEqual(duracion_legible(3600 + 120), "1 h 2 min")
        self.assertEqual(duracion_legible(86400 * 2 + 3600 * 3 + 60 * 4), "2 d 3 h 4 min")


class TestNiveles(unittest.TestCase):
    def test_uso(self):
        self.assertEqual(nivel(50, "cpu"), "ok")
        self.assertEqual(nivel(85, "cpu"), "atencion")
        self.assertEqual(nivel(97, "cpu"), "critico")
        self.assertEqual(nivel(None, "ram"), "sin_datos")

    def test_bateria_al_reves(self):
        self.assertEqual(nivel(80, "bateria_baja"), "ok")
        self.assertEqual(nivel(15, "bateria_baja"), "atencion")
        self.assertEqual(nivel(5, "bateria_baja"), "critico")


class TestGPU(unittest.TestCase):
    def test_lee_salida_nvidia_smi(self):
        g = leer_gpu_nvidia("NVIDIA GeForce RTX 4050 Laptop GPU, 43.75, 39, 610, 6141, 12.5\n")
        self.assertEqual(len(g), 1)
        self.assertEqual(g[0]["nombre"], "NVIDIA GeForce RTX 4050 Laptop GPU")
        self.assertAlmostEqual(g[0]["temp_c"], 43.75)
        self.assertEqual(g[0]["vram_total_mb"], 6141)

    def test_campos_no_disponibles(self):
        g = leer_gpu_nvidia("Placa X, [N/A], 10, 100, 2000, [N/A]\n")
        self.assertIsNone(g[0]["temp_c"])
        self.assertIsNone(g[0]["potencia_w"])

    def test_salida_vacia(self):
        self.assertEqual(leer_gpu_nvidia(""), [])


class TestAvisos(unittest.TestCase):
    def base(self):
        return {"cpu": {"pct": 10, "nivel": "ok"}, "ram": {"pct": 40, "nivel": "ok"}, "discos": [],
                "gpus": [], "bateria": None, "encendida_seg": 3600}

    def test_sin_avisos(self):
        self.assertEqual(avisos(self.base()), [])

    def test_ordena_por_gravedad(self):
        d = self.base()
        d["ram"] = {"pct": 88, "nivel": "atencion"}
        d["discos"] = [{"unidad": "C:\\", "pct": 97, "libre": 10 * 1024 ** 3, "nivel": "critico"}]
        a = avisos(d)
        self.assertEqual([x["nivel"] for x in a], ["critico", "atencion"])
        self.assertIn("Disco C:", a[0]["texto"])

    def test_aviso_reinicio(self):
        d = self.base(); d["encendida_seg"] = 20 * 86400
        self.assertIn("reiniciar", avisos(d)[0]["texto"])


class TestRecoleccionReal(unittest.TestCase):
    """Lee el estado real de la PC donde corre la prueba (no cambia nada)."""

    def test_estructura(self):
        d = Recolector().recolectar()
        for clave in ("momento", "cpu", "ram", "swap", "discos", "gpus", "procesos", "velocidades", "avisos"):
            self.assertIn(clave, d)
        self.assertTrue(0 <= d["ram"]["pct"] <= 100)
        self.assertGreater(len(d["discos"]), 0)
        json.dumps(d)  # tiene que poder viajar como JSON


class TestServidor(unittest.TestCase):
    def test_pagina_y_api(self):
        from panel.servidor import crear_servidor
        srv = crear_servidor(0)  # puerto libre cualquiera
        hilo = threading.Thread(target=srv.serve_forever, daemon=True)
        hilo.start()
        try:
            base = f"http://127.0.0.1:{srv.server_address[1]}"
            html = urllib.request.urlopen(base + "/", timeout=10).read().decode("utf-8")
            self.assertIn("Panel de salud de la PC", html)
            datos = json.loads(urllib.request.urlopen(base + "/api/estado", timeout=15).read())
            self.assertIn("cpu", datos)
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(base + "/no-existe", timeout=10)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
