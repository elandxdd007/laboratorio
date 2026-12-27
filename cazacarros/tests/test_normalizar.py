import unittest

from cazacarros.normalizar import detectar_estado_titulo, normalizar
from cazacarros.textos import limpiar
from tests.ayuda_nucleo import anuncio


class TestNormalizar(unittest.TestCase):
    def test_marca_modelo_anio_desde_titulo(self):
        n = normalizar(anuncio(titulo="2009 chevy cobalt LS", texto=""))
        self.assertEqual((n.anio, n.marca, n.modelo, n.carroceria), (2009, "Chevrolet", "Cobalt", "sedan"))

    def test_marca_explicita_canonica(self):
        n = normalizar(anuncio(titulo="x", marca="vw", modelo="jetta"))
        self.assertEqual((n.marca, n.modelo), ("Volkswagen", "Jetta"))

    def test_millaje(self):
        self.assertEqual(normalizar(anuncio(texto="158k miles", millaje=None)).millaje, 158000)
        self.assertEqual(normalizar(anuncio(texto="tiene 158,000 millas", millaje=None)).millaje, 158000)
        self.assertEqual(normalizar(anuncio(texto="Mileage: 123456", millaje=None)).millaje, 123456)

    def test_transmision(self):
        self.assertEqual(normalizar(anuncio(titulo="2005 Civic 5 speed")).transmision, "manual")
        self.assertEqual(normalizar(anuncio(texto="stick shift, runs great")).transmision, "manual")
        self.assertEqual(normalizar(anuncio(titulo="Sentra 2009 estándar")).transmision, "manual")
        self.assertEqual(normalizar(anuncio(texto="automatic transmission")).transmision, "automatica")
        self.assertIsNone(normalizar(anuncio(texto="comes with owners manual")).transmision)
        self.assertIsNone(normalizar(anuncio(texto="manual windows and locks")).transmision)
        self.assertIsNone(normalizar(anuncio(texto="automatic headlights")).transmision)
        self.assertEqual(normalizar(anuncio(transmision="Automatic")).transmision, "automatica")

    def test_carroceria(self):
        self.assertEqual(normalizar(anuncio(titulo="2006 Ford F-150 4 door")).carroceria, "pickup")
        self.assertEqual(normalizar(anuncio(titulo="2004 Honda Civic EX", texto="2 door coupe")).carroceria, "cupe")
        self.assertEqual(normalizar(anuncio(titulo="2010 Honda CR-V")).carroceria, "suv")
        self.assertEqual(normalizar(anuncio(titulo="2008 Dodge Grand Caravan")).carroceria, "van")
        self.assertEqual(normalizar(anuncio(titulo="x", carroceria="Sport Utility")).carroceria, "suv")
        self.assertIsNone(normalizar(anuncio(titulo="carro barato", texto="")).carroceria)
        self.assertEqual(normalizar(anuncio(titulo="2006 Kia Spectra", texto="4 door, selling because I bought a truck")
                                    ).carroceria, "sedan")

    def test_estado_titulo(self):
        t = lambda s: detectar_estado_titulo(limpiar(s))
        self.assertEqual(t("salvage title"), "salvage")
        self.assertEqual(t("Rebuilt title, runs"), "rebuilt")
        self.assertEqual(t("bonded title"), "bonded")
        self.assertEqual(t("no title, bill of sale only"), "sin_titulo")
        self.assertEqual(t("clean title"), "limpio")
        self.assertEqual(t("título limpio a mi nombre"), "limpio")
        self.assertEqual(t("clean title, rebuilt engine 20k ago"), "limpio")
        self.assertEqual(t("clean title, never salvage"), "limpio")
        self.assertIsNone(t("no title issues"))
        self.assertEqual(t("clean title... well it was salvage before"), "salvage")  # gana el peor

    def test_vin_del_texto(self):
        n = normalizar(anuncio(texto="VIN 1HGCM82633A004352 ask me"))
        self.assertEqual(n.vin, "1HGCM82633A004352")

    def test_no_modifica_original(self):
        a = anuncio(titulo="2009 chevy cobalt")
        normalizar(a)
        self.assertIsNone(a.marca)


if __name__ == "__main__":
    unittest.main()
