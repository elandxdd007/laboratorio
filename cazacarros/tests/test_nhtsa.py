"""Pruebas de cazacarros.fuentes.nhtsa — sin red (fixtures guardados de una consulta real a NHTSA el 2026-12-27)."""
import os
import sys
import unittest
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apoyo_fuentes import RedFalsa, asegurar_modelos, fixture  # noqa: E402

asegurar_modelos()
from cazacarros.fuentes import nhtsa  # noqa: E402

VIN = "1HGCM82633A004352"  # VIN público de ejemplo muy usado (Honda Accord 2003); respuesta real en fixtures


class TestValidarVin(unittest.TestCase):
    def test_vin_valido(self):
        self.assertEqual(nhtsa.validar_vin(VIN), (True, ""))
        self.assertTrue(nhtsa.vin_valido(" 1hgcm82633a004352 "))

    def test_digito_verificador(self):
        self.assertEqual(nhtsa.digito_verificador(VIN), "3")
        self.assertEqual(nhtsa.digito_verificador("11111111111111111"), "1")

    def test_digito_x(self):
        # Construye un VIN cuyo resto sea 10 -> 'X'
        base = list("1M8GDM9AXKP042788")
        self.assertEqual(nhtsa.digito_verificador("".join(base)), "X")
        self.assertTrue(nhtsa.vin_valido("1M8GDM9AXKP042788"))

    def test_largo_incorrecto(self):
        ok, motivo = nhtsa.validar_vin("1HGCM82633A00435")
        self.assertFalse(ok)
        self.assertIn("17", motivo)

    def test_letras_prohibidas(self):
        ok, motivo = nhtsa.validar_vin("1HGCM82633AO04352")
        self.assertFalse(ok)
        self.assertIn("O", motivo)

    def test_digito_mal(self):
        ok, motivo = nhtsa.validar_vin("1HGCM82603A004352")
        self.assertFalse(ok)
        self.assertIn("dígito verificador", motivo)


class TestDecodificar(unittest.TestCase):
    def setUp(self):
        nhtsa.limpiar_cache()

    def test_decodifica_con_fixture_real(self):
        with RedFalsa({"vpic.nhtsa.dot.gov": fixture("nhtsa_vin_1HGCM82633A004352.json")}) as red:
            d = nhtsa.decodificar_vin(VIN)
        self.assertEqual(d["anio"], 2003)
        self.assertEqual(d["marca"], "Honda")
        self.assertEqual(d["modelo"], "Accord")
        self.assertEqual(d["version"], "EX-V6")
        self.assertEqual(d["carroceria"], "cupe")
        self.assertEqual(d["transmision"], "automatica")
        self.assertTrue(d["decodificado_ok"])
        self.assertTrue(d["valido"])
        url = red.urls()[0]
        self.assertIn("/api/vehicles/DecodeVinValues/" + VIN, url)
        self.assertIn("format=json", url)
        self.assertEqual(red.pedidos[0].get_header("User-agent"), "cazacarros/0.1 (uso personal)")

    def test_vin_invalido_no_sale_a_la_red(self):
        with RedFalsa({}) as red:
            d = nhtsa.decodificar_vin("ABC")
        self.assertFalse(d["valido"])
        self.assertIn("error", d)
        self.assertEqual(red.pedidos, [])

    def test_digito_mal_consulta_igual_y_avisa(self):
        with RedFalsa({"vpic.nhtsa.dot.gov": fixture("nhtsa_vin_1HGCM82633A004352.json")}):
            d = nhtsa.decodificar_vin("1HGCM82603A004352")
        self.assertFalse(d["valido"])
        self.assertIn("advertencia", d)

    def test_cache_evita_segunda_llamada(self):
        with RedFalsa({"SEQ:vpic.nhtsa.dot.gov": [fixture("nhtsa_vin_1HGCM82633A004352.json")]}) as red:
            nhtsa.decodificar_vin(VIN)
            nhtsa.decodificar_vin(VIN)
        self.assertEqual(len(red.pedidos), 1)

    def test_error_de_red_no_explota_y_reintenta_una_vez(self):
        errores = [urllib.error.URLError("sin internet"), urllib.error.URLError("sin internet")]
        with RedFalsa({"SEQ:vpic.nhtsa.dot.gov": errores}) as red:
            d = nhtsa.decodificar_vin(VIN)
        self.assertIn("error", d)
        self.assertEqual(len(red.pedidos), 2)

    def test_reintento_con_exito(self):
        with RedFalsa({"SEQ:vpic.nhtsa.dot.gov": [503, fixture("nhtsa_vin_1HGCM82633A004352.json")]}) as red:
            d = nhtsa.decodificar_vin(VIN)
        self.assertEqual(d["marca"], "Honda")
        self.assertEqual(len(red.pedidos), 2)


class TestRecallsYQuejas(unittest.TestCase):
    def setUp(self):
        nhtsa.limpiar_cache()

    def test_recalls_fixture_real(self):
        crudo = fixture("nhtsa_recalls_honda_accord_2003.json")
        with RedFalsa({"api.nhtsa.gov/recalls/recallsByVehicle": crudo}) as red:
            lista = nhtsa.recalls("Honda", "Accord", 2003)
        de_fabrica = [r for r in crudo["results"] if r["NHTSACampaignNumber"][2] != "E"]
        self.assertEqual(len(lista), len(de_fabrica))
        self.assertTrue(all(not r["es_de_equipo"] for r in lista))
        primero = lista[0]
        self.assertEqual(primero["campania"], "19V182000")
        self.assertEqual(primero["fecha"], "2019-03-06")
        self.assertIn("AIR BAGS", primero["componente"])
        url = red.urls()[0]
        self.assertIn("make=HONDA", url)
        self.assertIn("model=ACCORD", url)
        self.assertIn("modelYear=2003", url)

    def test_recalls_con_equipo(self):
        crudo = fixture("nhtsa_recalls_honda_accord_2003.json")
        with RedFalsa({"recallsByVehicle": crudo}):
            lista = nhtsa.recalls("Honda", "Accord", 2003, incluir_equipo=True)
        self.assertEqual(len(lista), crudo["Count"])

    def test_fecha_dia_mayor_que_12(self):
        self.assertEqual(nhtsa._fecha_iso("27/06/2019", "dmy"), "2019-06-27")
        self.assertEqual(nhtsa._fecha_iso("12/18/2026", "mdy"), "2026-12-18")
        self.assertEqual(nhtsa._fecha_iso("18/12/2026", "mdy"), "2026-12-18")

    def test_quejas_fixture_real(self):
        with RedFalsa({"complaintsByVehicle": fixture("nhtsa_quejas_honda_accord_2003.json")}):
            lista = nhtsa.quejas("Honda", "Accord", 2003)
        self.assertEqual(len(lista), 5)
        self.assertEqual(lista[0]["fecha"], "2026-12-18")
        self.assertEqual(lista[0]["componentes"], ["AIR BAGS"])
        res = nhtsa.resumen_quejas(lista)
        self.assertEqual(res["total"], 5)
        self.assertTrue(res["por_componente"])

    def test_sin_datos_o_error_devuelve_lista_vacia(self):
        with RedFalsa({"recallsByVehicle": 400}):
            self.assertEqual(nhtsa.recalls("Marca", "Inexistente", 1999), [])
        self.assertEqual(nhtsa.recalls("", "Accord", 2003), [])


if __name__ == "__main__":
    unittest.main()
