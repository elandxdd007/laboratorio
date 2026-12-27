import csv
import tempfile
import unittest
from pathlib import Path

from cazacarros.reparaciones import TABLA_DEFAULT, cargar_tabla, detectar_fallas, estimar, estimar_con_config, nombre_falla
from tests.ayuda_nucleo import config_prueba

COLUMNAS = ["clave", "nombre", "patrones", "costo_piezas", "horas", "dificultad", "grave", "incluye", "nota"]

CASOS = {
    "battery is dead": "bateria",
    "bad alternator, battery light on": "alternador",
    "needs a starter": "arranque",
    "water pump leaking": "bomba_agua",
    "thermostat stuck": "termostato",
    "radiator is cracked": "radiador",
    "brakes squeak": "frenos_pastillas",
    "warped rotors": "rotores",
    "misfire on cylinder 2": "bujias_bobinas",
    "bad o2 sensor": "sensor_o2",
    "check engine light p0420, needs catalytic converter": "catalizador",
    "cv axle clicking when turning": "cv_axle",
    "struts are worn, bouncy ride": "amortiguadores",
    "AC needs recharge": "ac_recarga",
    "ac compressor is locked": "ac_compresor",
    "timing belt is due": "correa_distribucion",
    "valve cover gasket leaking oil": "junta_tapa_valvulas",
    "check engine light on": "check_engine",
    "bald tires": "neumaticos",
    "clutch slipping": "embrague",
    "cranks but won't start, probably fuel pump": "bomba_combustible",
    "serpentine belt squealing": "correa_serpentina",
    "radiator fan not working": "ventilador",
    "head gasket blown": "junta_culata",
    "power steering pump whines": "direccion_hidraulica",
    "window won't roll down": "elevavidrios",
    "cracked windshield": "parabrisas",
    "only one key": "llave",
    "le falla el termostato": "termostato",
    "necesita frenos y llantas lisas": "frenos_pastillas",
}


class TestTabla(unittest.TestCase):
    def test_tabla_completa(self):
        with open(TABLA_DEFAULT, encoding="utf-8") as fh:
            lector = csv.DictReader(fh)
            self.assertEqual(lector.fieldnames, COLUMNAS)
            filas = list(lector)
        self.assertGreaterEqual(len(filas), 25)
        claves = [f["clave"] for f in filas]
        self.assertEqual(len(claves), len(set(claves)))
        for f in filas:
            self.assertGreater(float(f["costo_piezas"]), 0, f["clave"])
            self.assertIn(int(f["dificultad"]), range(1, 6), f["clave"])
            self.assertIn(f["grave"], ("si", "no"), f["clave"])
            self.assertTrue(f["nota"], f["clave"])
            for inc in filter(None, f["incluye"].split(";")):
                self.assertIn(inc, claves, f"{f['clave']} incluye {inc} que no existe")
        self.assertEqual(len(cargar_tabla()), len(filas))   # todos los patrones compilan

    def test_costos_razonables(self):
        t = {f["clave"]: f for f in cargar_tabla()}
        self.assertLess(t["bateria"]["costo_piezas"], 250)
        self.assertLess(t["termostato"]["costo_piezas"], t["radiador"]["costo_piezas"])
        self.assertTrue(t["junta_culata"]["grave"])
        self.assertFalse(t["bomba_agua"]["grave"])


class TestDeteccion(unittest.TestCase):
    def test_casos(self):
        for texto, clave in CASOS.items():
            claves = [f["clave"] for f in detectar_fallas(texto)]
            self.assertIn(clave, claves, f"{texto!r} -> {claves}")

    def test_ya_reparado_y_negado_no_cuenta(self):
        for texto in ["new battery", "brand new tires", "alternator was replaced", "replaced water pump last year",
                      "timing belt and water pump done", "no check engine light", "batería nueva", "new brakes and rotors",
                      "AC blows cold", "no leaks"]:
            self.assertEqual(detectar_fallas(texto), [], texto)

    def test_incluye_no_cuenta_doble(self):
        claves = [f["clave"] for f in detectar_fallas("needs timing belt, water pump leaking")]
        self.assertIn("correa_distribucion", claves)
        self.assertNotIn("bomba_agua", claves)
        claves = [f["clave"] for f in detectar_fallas("AC compressor bad, needs freon")]
        self.assertEqual(claves, ["ac_compresor"])
        claves = [f["clave"] for f in detectar_fallas("doesn't start, bad battery")]
        self.assertEqual(claves, ["bateria"])
        claves = [f["clave"] for f in detectar_fallas("check engine light on, misfire")]
        self.assertEqual(claves, ["bujias_bobinas"])

    def test_evidencia(self):
        f = detectar_fallas("Runs ok. Water pump leaking a bit.")[0]
        self.assertIn("water pump leaking", f["evidencia"])


class TestEstimar(unittest.TestCase):
    def test_suma_simple(self):
        f = detectar_fallas("needs brakes, AC needs recharge")
        self.assertEqual(estimar(f), 45 + 50)
        self.assertEqual(estimar([]), 0)

    def test_base_imprevistos_y_tarifa(self):
        f = [{"costo_piezas": 100.0, "horas": 2.0}]
        self.assertEqual(estimar(f, base=50, imprevistos=0.15), 165.0)
        self.assertEqual(estimar(f, tarifa_hora=20), 140.0)
        cfg = config_prueba()
        self.assertEqual(estimar_con_config(f, cfg), round(cfg["reparacion_base"] + 100 * (1 + cfg["reparacion_imprevistos"]), 2))

    def test_tabla_editable(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "fallas.csv"
            with open(p, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(COLUMNAS)
                w.writerow(["espejo", "Espejo roto", r"\bbroken mirror\b", "35", "0.5", "1", "no", "", "estimado"])
            f = detectar_fallas("broken mirror on driver side", str(p))
            self.assertEqual([x["clave"] for x in f], ["espejo"])
            self.assertEqual(estimar(f), 35)

    def test_nombre(self):
        self.assertEqual(nombre_falla("bomba_agua"), "Bomba de agua")
        self.assertEqual(nombre_falla("no_existe"), "no existe")


if __name__ == "__main__":
    unittest.main()
