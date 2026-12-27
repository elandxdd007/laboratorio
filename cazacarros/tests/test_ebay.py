"""Pruebas de cazacarros.fuentes.ebay — sin red, con respuestas de ejemplo armadas según la doc oficial."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apoyo_fuentes import CONFIG, RedFalsa, asegurar_modelos, fixture  # noqa: E402

asegurar_modelos()
from cazacarros.fuentes import ebay  # noqa: E402

SECRETOS = {"EBAY_CLIENT_ID": "IdDePrueba-123", "EBAY_CLIENT_SECRET": "SecretoDePrueba-456"}
TOKEN = {"access_token": "v^1.1#token-de-prueba", "expires_in": 7200, "token_type": "Application Access Token"}


def red_ebay(**extra):
    mapa = {"/identity/v1/oauth2/token": TOKEN,
            "/buy/browse/v1/item_summary/search": fixture("ebay_ejemplo.json"),
            "/buy/browse/v1/item/v1%7C110000000001%7C0": fixture("ebay_item_ejemplo.json"),
            "/buy/browse/v1/item/v1%7C110000000002%7C0": 404}
    for k in extra:
        if k.startswith("SEQ:"):
            mapa.pop(k[4:], None)
    mapa.update(extra)
    return RedFalsa(mapa)


class TestEbay(unittest.TestCase):
    def test_sin_claves(self):
        f = ebay.Ebay()
        self.assertEqual(f.disponible({}), (False, "falta EBAY_CLIENT_ID y EBAY_CLIENT_SECRET"))
        self.assertEqual(f.disponible({"EBAY_CLIENT_ID": "x"}), (False, "falta EBAY_CLIENT_SECRET"))
        with RedFalsa({}) as red:
            self.assertEqual(f.buscar(CONFIG, {}), [])
        self.assertEqual(red.pedidos, [])

    def test_buscar_mapea_y_enriquece_con_detalle(self):
        with red_ebay() as red:
            anuncios = ebay.Ebay().buscar(CONFIG, SECRETOS)
        self.assertEqual(len(anuncios), 2)
        corolla, focus = anuncios

        self.assertEqual(corolla.fuente, "ebay")
        self.assertEqual(corolla.id_fuente, "v1|110000000001|0")
        self.assertEqual((corolla.anio, corolla.marca, corolla.modelo, corolla.version), (2006, "Toyota", "Corolla", "CE"))
        self.assertEqual(corolla.precio, 2100.0)
        self.assertEqual(corolla.millaje, 187450)
        self.assertEqual(corolla.vin, "1NXBR32E06Z000004")
        self.assertEqual(corolla.transmision, "manual")
        self.assertEqual(corolla.carroceria, "sedan")
        self.assertEqual(corolla.estado_titulo, "limpio")
        self.assertEqual(corolla.vendedor, "particular")
        self.assertEqual(corolla.distancia_millas, 12.0)
        self.assertEqual(corolla.zip, "770**")
        self.assertEqual(len(corolla.fotos), 2)
        self.assertFalse(corolla.es_subasta)
        self.assertIn("AC", corolla.texto)

        self.assertTrue(focus.es_subasta)
        self.assertEqual(focus.precio, 875.0)  # puja actual, no el "cómpralo ya"
        self.assertEqual(focus.datos_extra.get("precio_compralo_ya"), "2400.00")
        self.assertEqual((focus.anio, focus.marca, focus.modelo), (2004, "Ford", "Focus"))
        self.assertEqual(focus.carroceria, "hatchback")
        self.assertEqual(focus.vendedor, "dealer")
        self.assertAlmostEqual(focus.distancia_millas, 24.9, places=1)

        urls = red.urls()
        self.assertIn("oauth2/token", urls[0])
        busqueda = [u for u in urls if "item_summary/search" in u][0]
        for esperado in ("category_ids=6001", "price:[..2500]", "priceCurrency:USD", "pickupPostalCode:77001",
                         "pickupRadius:50", "pickupRadiusUnit:mi", "deliveryOptions:{SELLER_ARRANGED_LOCAL_PICKUP}",
                         "buyingOptions:{FIXED_PRICE|AUCTION|BEST_OFFER|CLASSIFIED_AD}",
                         "aspect_filter=categoryId:6001,Body Type:{Sedan|Coupe|Hatchback}"):
            self.assertIn(esperado, busqueda.replace("+", " "))
        pedido_token = red.pedidos[0]
        self.assertEqual(pedido_token.get_method(), "POST")
        self.assertTrue(pedido_token.get_header("Authorization").startswith("Basic "))
        self.assertIn(b"grant_type=client_credentials", pedido_token.data)
        pedido_busqueda = [r for r in red.pedidos if "item_summary" in r.full_url][0]
        self.assertEqual(pedido_busqueda.get_header("Authorization"), "Bearer " + TOKEN["access_token"])

    def test_token_se_reusa(self):
        f = ebay.Ebay()
        with red_ebay(**{"SEQ:/identity/v1/oauth2/token": [TOKEN]}) as red:
            f.buscar(dict(CONFIG, ebay_detalle_max=0), SECRETOS)
            f.buscar(dict(CONFIG, ebay_detalle_max=0), SECRETOS)
        self.assertEqual(sum("oauth2/token" in u for u in red.urls()), 1)
        self.assertFalse(any("/buy/browse/v1/item/" in u for u in red.urls()))

    def test_token_rechazado_no_explota_ni_muestra_secreto(self):
        with RedFalsa({"/identity/v1/oauth2/token": 401}):
            with self.assertLogs("cazacarros.fuentes.ebay", level="WARNING") as logs:
                self.assertEqual(ebay.Ebay().buscar(CONFIG, SECRETOS), [])
        texto = "\n".join(logs.output)
        self.assertNotIn(SECRETOS["EBAY_CLIENT_SECRET"], texto)
        self.assertNotIn(SECRETOS["EBAY_CLIENT_ID"], texto)

    def test_sin_filtro_de_carroceria(self):
        with red_ebay() as red:
            ebay.Ebay().buscar(dict(CONFIG, ebay_filtrar_carroceria=False, ebay_detalle_max=0), SECRETOS)
        self.assertFalse(any("aspect_filter" in u for u in red.urls()))

    def test_titulo_salvage_desde_aspecto(self):
        item = dict(fixture("ebay_item_ejemplo.json"))
        item["localizedAspects"] = [{"name": "Vehicle Title", "value": "Salvage"}]
        a = ebay.a_anuncio(item)
        self.assertEqual(a.estado_titulo, "salvage")


if __name__ == "__main__":
    unittest.main()
