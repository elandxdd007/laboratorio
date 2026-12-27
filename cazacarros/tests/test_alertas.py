"""Pruebas de las alertas (Discord/Telegram). Sin red: urlopen está simulado."""
import io
import json
import logging
import unittest
import urllib.error
from types import SimpleNamespace
from unittest import mock

from cazacarros.salidas import alertas

# Secretos FALSOS a propósito: no tienen el formato de uno real (así no los confunde ningún detector de secretos).
WEBHOOK = "https://discord.com/api/webhooks/0/FALSO"
TOKEN = "000:FALSO"
CHAT = "55501234"


def anuncio(**kw):
    base = dict(fuente="marketcheck", id_fuente="mc-1", clave="marketcheck:mc-1", url="https://ejemplo.com/carro/1",
                titulo="2008 Honda Civic LX manual", texto="runs great", precio=2200.0, anio=2008, marca="Honda",
                modelo="Civic", version="LX", millaje=168000, transmision="manual", carroceria="sedan", vin=None,
                zip="77494", distancia_millas=6.0, dias_publicado=21, fotos=["https://fotos.ejemplo.com/1.jpg"],
                vendedor="particular", estado_titulo="limpio", es_subasta=False, fecha_visto="", datos_extra={})
    base.update(kw)
    return SimpleNamespace(**base)


def evaluacion(**kw):
    base = dict(clave="marketcheck:mc-1", descartado=False, motivos_descarte=[], senales_positivas=["manual"],
                senales_riesgo=[], fallas_detectadas=["ac_recarga"], reparacion_estimada=150.0, valor_reventa=5200.0,
                n_comparables=3, costos={"impuesto": 137.5, "titulo_registro": 100.0}, ganancia=2400.0, puntaje=86,
                desglose_puntaje={"ganancia": 40}, oferta_sugerida=1900.0,
                explicacion="Buen negocio: Civic manual con poco arreglo.\nRevisá el A/C.\nOfrecé $1,900.",
                checklist=["Título a nombre del vendedor"], recalls=[], vin_decodificado={})
    base.update(kw)
    return SimpleNamespace(**base)


class RespuestaFalsa(io.BytesIO):
    def __init__(self, status=204):
        super().__init__(b"")
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _cuerpo(llamada):
    req = llamada.args[0]
    return req.full_url, json.loads(req.data.decode("utf-8"))


class CapturaLog(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.textos = []

    def emit(self, record):
        self.textos.append(record.getMessage())


class TestAlertas(unittest.TestCase):
    def setUp(self):
        self.log = CapturaLog()
        alertas.log.addHandler(self.log)
        alertas.log.setLevel(logging.DEBUG)
        self.addCleanup(alertas.log.removeHandler, self.log)

    def assertSinSecretos(self, mensajes):
        todo = "\n".join(mensajes) + "\n" + "\n".join(self.log.textos)
        for secreto in (WEBHOOK, TOKEN, "FALSO"):
            self.assertNotIn(secreto, todo)

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_sin_secretos_no_manda_nada_y_lo_dice(self, urlopen):
        msgs = alertas.enviar(anuncio(), evaluacion(), {})
        urlopen.assert_not_called()
        self.assertEqual(len(msgs), 1)
        self.assertIn("sin secretos", msgs[0])

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_discord_embed_completo(self, urlopen):
        urlopen.return_value = RespuestaFalsa(204)
        msgs = alertas.enviar(anuncio(), evaluacion(), {"DISCORD_WEBHOOK_URL": WEBHOOK})
        self.assertEqual(urlopen.call_count, 1)
        url, datos = _cuerpo(urlopen.call_args)
        self.assertEqual(url, WEBHOOK)
        embed = datos["embeds"][0]
        self.assertEqual(embed["title"], "2008 Honda Civic LX manual")
        self.assertEqual(embed["url"], "https://ejemplo.com/carro/1")
        self.assertEqual(embed["image"]["url"], "https://fotos.ejemplo.com/1.jpg")
        campos = {f["name"]: f["value"] for f in embed["fields"]}
        self.assertEqual(campos["Precio"], "$2,200")
        self.assertEqual(campos["Ganancia estimada"], "$2,400")
        self.assertEqual(campos["Puntaje"], "86/100")
        self.assertEqual(campos["Oferta sugerida"], "$1,900")
        self.assertIn("Revisá el A/C", embed["description"])
        self.assertEqual(datos["allowed_mentions"], {"parse": []})  # nada de @everyone desde un anuncio
        self.assertTrue(any("discord: enviado" in m for m in msgs))
        self.assertSinSecretos(msgs)

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_subasta_dice_puja_maxima(self, urlopen):
        urlopen.return_value = RespuestaFalsa(204)
        alertas.enviar(anuncio(es_subasta=True), evaluacion(), {"DISCORD_WEBHOOK_URL": WEBHOOK})
        _, datos = _cuerpo(urlopen.call_args)
        campos = {f["name"]: f["value"] for f in datos["embeds"][0]["fields"]}
        self.assertEqual(campos["Puja máxima"], "$1,900")
        self.assertNotIn("Oferta sugerida", campos)
        self.assertIn("Pujá como máximo: $1,900", alertas.resumen_texto(anuncio(es_subasta=True), evaluacion()))
        self.assertIn("Ofrecé hasta: $1,900", alertas.resumen_texto(anuncio(), evaluacion()))

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_telegram_con_foto(self, urlopen):
        urlopen.return_value = RespuestaFalsa(200)
        msgs = alertas.enviar(anuncio(), evaluacion(), {"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": CHAT})
        url, datos = _cuerpo(urlopen.call_args)
        self.assertTrue(url.endswith("/sendPhoto"))
        self.assertEqual(datos["chat_id"], CHAT)
        self.assertEqual(datos["photo"], "https://fotos.ejemplo.com/1.jpg")
        self.assertIn("$2,200", datos["caption"])
        self.assertIn("Ganancia estimada: $2,400", datos["caption"])
        self.assertIn("https://ejemplo.com/carro/1", datos["caption"])
        self.assertTrue(any("telegram: enviado" in m for m in msgs))
        self.assertSinSecretos(msgs)

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_telegram_sin_foto_usa_sendmessage(self, urlopen):
        urlopen.return_value = RespuestaFalsa(200)
        alertas.enviar(anuncio(fotos=[]), evaluacion(), {"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": CHAT})
        url, datos = _cuerpo(urlopen.call_args)
        self.assertTrue(url.endswith("/sendMessage"))
        self.assertIn("Honda Civic", datos["text"])

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_telegram_foto_rechazada_reintenta_sin_foto(self, urlopen):
        error = urllib.error.HTTPError(f"https://api.telegram.org/bot{TOKEN}/sendPhoto", 400, "Bad Request", {}, None)
        urlopen.side_effect = [error, RespuestaFalsa(200)]
        msgs = alertas.enviar(anuncio(), evaluacion(), {"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": CHAT})
        self.assertEqual(urlopen.call_count, 2)
        self.assertTrue(urlopen.call_args.args[0].full_url.endswith("/sendMessage"))
        self.assertSinSecretos(msgs)

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_errores_de_red_no_filtran_secretos(self, urlopen):
        urlopen.side_effect = urllib.error.URLError(f"falló {WEBHOOK} y bot{TOKEN}")
        msgs = alertas.enviar(anuncio(fotos=[]), evaluacion(),
                              {"DISCORD_WEBHOOK_URL": WEBHOOK, "TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": CHAT})
        self.assertEqual(len(msgs), 2)
        self.assertTrue(all("no se pudo conectar" in m for m in msgs))
        self.assertSinSecretos(msgs)

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_error_http_no_filtra_secretos(self, urlopen):
        urlopen.side_effect = urllib.error.HTTPError(WEBHOOK, 404, "Unknown Webhook", {}, None)
        msgs = alertas.enviar(anuncio(), evaluacion(), {"DISCORD_WEBHOOK_URL": WEBHOOK})
        self.assertEqual(msgs, ["discord: error HTTP 404"])
        self.assertSinSecretos(msgs)

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_dry_run_no_manda(self, urlopen):
        msgs = alertas.enviar(anuncio(), evaluacion(),
                              {"DISCORD_WEBHOOK_URL": WEBHOOK, "TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": CHAT},
                              dry_run=True)
        urlopen.assert_not_called()
        self.assertEqual(len(msgs), 2)
        self.assertTrue(all("prueba, no se mandó" in m for m in msgs))
        self.assertSinSecretos(msgs)

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_webhook_que_no_es_de_discord_no_se_usa(self, urlopen):
        msgs = alertas.enviar(anuncio(), evaluacion(), {"DISCORD_WEBHOOK_URL": "https://malo.example/robar"})
        urlopen.assert_not_called()
        self.assertIn("no parece un webhook", msgs[0])

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_enlaces_peligrosos_no_van_en_el_aviso(self, urlopen):
        urlopen.return_value = RespuestaFalsa(204)
        alertas.enviar(anuncio(url="javascript:alert(1)", fotos=["http://inseguro/1.jpg"]), evaluacion(),
                       {"DISCORD_WEBHOOK_URL": WEBHOOK})
        _, datos = _cuerpo(urlopen.call_args)
        self.assertNotIn("url", datos["embeds"][0])
        self.assertNotIn("image", datos["embeds"][0])


class TestAntiSpam(unittest.TestCase):
    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_no_reenvia_salvo_que_baje_de_precio(self, urlopen):
        urlopen.side_effect = lambda *a, **k: RespuestaFalsa(204)
        registro = alertas.RegistroAlertas(":memory:")
        self.addCleanup(registro.cerrar)
        secretos = {"DISCORD_WEBHOOK_URL": WEBHOOK}

        alertas.enviar(anuncio(), evaluacion(), secretos, registro=registro)
        self.assertEqual(urlopen.call_count, 1)

        msgs = alertas.enviar(anuncio(), evaluacion(), secretos, registro=registro)  # igual precio
        self.assertEqual(urlopen.call_count, 1)
        self.assertIn("no se reenvía", msgs[0])

        msgs = alertas.enviar(anuncio(precio=2300.0), evaluacion(), secretos, registro=registro)  # subió
        self.assertEqual(urlopen.call_count, 1)

        msgs = alertas.enviar(anuncio(precio=1950.0), evaluacion(), secretos, registro=registro)  # bajó
        self.assertEqual(urlopen.call_count, 2)
        self.assertTrue(any("bajó de" in m for m in msgs))

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_de_marketcheck_solo_se_anota_clave_y_fecha(self, urlopen):
        urlopen.side_effect = lambda *a, **k: RespuestaFalsa(204)
        politica = {"marketcheck": "solo_evaluacion", "ebay": "6h"}.get
        registro = alertas.RegistroAlertas(":memory:", politica=lambda f: politica(f, "completo"))
        self.addCleanup(registro.cerrar)
        secretos = {"DISCORD_WEBHOOK_URL": WEBHOOK}

        alertas.enviar(anuncio(), evaluacion(), secretos, registro=registro)          # marketcheck
        fila = registro.con.execute("SELECT * FROM alertas_enviadas").fetchall()
        self.assertEqual(len(fila), 1)
        self.assertEqual(fila[0][0], "marketcheck:mc-1")
        self.assertIsNone(fila[0][1])                                                # sin precio
        self.assertTrue(fila[0][2])                                                  # con fecha
        msgs = alertas.enviar(anuncio(precio=1500.0), evaluacion(), secretos, registro=registro)
        self.assertEqual(urlopen.call_count, 1)                                      # sin precio no hay reenvío
        self.assertIn("no se reenvía", msgs[0])

        ebay = anuncio(fuente="ebay", id_fuente="e1", clave="ebay:e1")
        alertas.enviar(ebay, evaluacion(clave="ebay:e1"), secretos, registro=registro)
        self.assertEqual(registro.ultimo("ebay:e1")[0], 2200.0)                      # las demás sí guardan precio

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_si_fallo_el_envio_no_lo_anota(self, urlopen):
        urlopen.side_effect = urllib.error.URLError("sin internet")
        registro = alertas.RegistroAlertas(":memory:")
        self.addCleanup(registro.cerrar)
        alertas.enviar(anuncio(), evaluacion(), {"DISCORD_WEBHOOK_URL": WEBHOOK}, registro=registro)
        self.assertIsNone(registro.ultimo("marketcheck:mc-1"))

    @mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen")
    def test_dry_run_no_anota(self, urlopen):
        registro = alertas.RegistroAlertas(":memory:")
        self.addCleanup(registro.cerrar)
        alertas.enviar(anuncio(), evaluacion(), {"DISCORD_WEBHOOK_URL": WEBHOOK}, dry_run=True, registro=registro)
        self.assertIsNone(registro.ultimo("marketcheck:mc-1"))


class TestLimpiar(unittest.TestCase):
    def test_tapa_formas_conocidas_aunque_no_esten_en_secretos(self):
        # Se arman al correr (no quedan escritos en el archivo) con la FORMA de uno real: números y relleno.
        webhook = "https://discord.com/api/webhooks/" + "1" * 6 + "/" + "w" * 24
        token = "2" * 7 + ":" + "t" * 30
        limpio = alertas._limpiar(f"x {webhook} y bot{token} z", {})
        self.assertNotIn("w" * 24, limpio)
        self.assertNotIn("t" * 30, limpio)
        self.assertIn("***", limpio)


if __name__ == "__main__":
    unittest.main()
