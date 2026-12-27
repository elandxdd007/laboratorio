"""Pruebas de la consola (cli.py) y del flujo buscar/demo. Sin red: fuentes y núcleo simulados donde hace falta."""
import contextlib
import importlib.util
import io
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from cazacarros import cli
from cazacarros.salidas import flujo

SECRETO = "https://discord.com/api/webhooks/0/FALSO-cli"  # falso a propósito


def correr(argv):
    salida, errores = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(salida), contextlib.redirect_stderr(errores):
        codigo = cli.main(argv)
    return codigo, salida.getvalue(), errores.getvalue()


def anuncio(id_, **kw):
    d = dict(fuente="falsa", id_fuente=id_, url=None, titulo=f"Carro {id_}", texto="", precio=2000.0, anio=2008,
             marca="Honda", modelo="Civic", version=None, millaje=150000, transmision="manual", carroceria="sedan",
             vin=None, zip=None, distancia_millas=5.0, dias_publicado=3, fotos=[], vendedor=None,
             estado_titulo="limpio", es_subasta=False, fecha_visto="", datos_extra={})
    d.update(kw)
    d["clave"] = f"{d['fuente']}:{d['id_fuente']}"
    return SimpleNamespace(**d)


def evaluacion(clave, **kw):
    d = dict(clave=clave, descartado=False, motivos_descarte=[], senales_positivas=[], senales_riesgo=[],
             fallas_detectadas=[], reparacion_estimada=100.0, valor_reventa=5000.0, n_comparables=3, costos={},
             ganancia=1500.0, puntaje=80, desglose_puntaje={}, oferta_sugerida=1800.0,
             explicacion="Vale la pena.", checklist=["Mirar el título"], recalls=[], vin_decodificado={})
    d.update(kw)
    return SimpleNamespace(**d)


class BaseFalsa:
    def __init__(self):
        self.guardados, self.evaluaciones, self.trans = [], [], []

    def listar(self, orden="puntaje", filtros=None):
        evs = {e.clave: e for e in self.evaluaciones}
        fuente = (filtros or {}).get("fuente")
        return [(a, evs.get(a.clave)) for a in self.guardados if not fuente or a.fuente == fuente]

    def borrar_fuente(self, fuente):
        antes = len(self.guardados)
        self.guardados = [a for a in self.guardados if a.fuente != fuente]
        return antes - len(self.guardados)

    def ventas_en_anio(self, anio=None):
        return len({t[0] for t in self.trans if t[1] == "venta" and t[3][:4] == str(anio)})

    def historial_precios(self, clave):
        return []

    def guardar_anuncio(self, a):
        self.guardados.append(a)

    def guardar_evaluacion(self, ev):
        self.evaluaciones.append(ev)

    def registrar_transaccion(self, clave, tipo, monto, fecha, notas):
        self.trans.append((clave, tipo, monto, fecha, notas))

    def transacciones(self):
        return list(self.trans)


class ConBaseFalsa(unittest.TestCase):
    def setUp(self):
        self.base = BaseFalsa()
        self.config = {"db": ":memory:", "ganancia_min": 800, "puntaje_alerta_min": 70, "precio_max": 2500}
        self.secretos = {"DISCORD_WEBHOOK_URL": SECRETO}
        for objetivo, valor in (("cazacarros.cli._cargar", lambda args: (self.config, self.secretos)),
                                ("cazacarros.salidas.flujo.abrir_base", lambda config: self.base)):
            p = mock.patch(objetivo, valor)
            p.start()
            self.addCleanup(p.stop)


class TestParser(unittest.TestCase):
    def test_comandos(self):
        p = cli.crear_parser()
        self.assertTrue(p.parse_args(["buscar", "--dry-run"]).dry_run)
        self.assertEqual(p.parse_args(["panel", "--puerto", "9000"]).puerto, 9000)
        a = p.parse_args(["registrar", "venta", "ebay:1", "3500", "--fecha", "2026-12-20"])
        self.assertEqual((a.tipo, a.clave, a.monto, a.fecha), ("venta", "ebay:1", 3500.0, "2026-12-20"))
        self.assertIsNone(p.parse_args([]).comando)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            p.parse_args(["registrar", "regalo", "x:1", "5"])


class TestComandos(ConBaseFalsa):
    def test_fuentes_dice_que_falta_y_no_muestra_secretos(self):
        estado = [("marketcheck", False, "falta MARKETCHECK_API_KEY"), ("ebay", True, "lista")]
        with mock.patch("cazacarros.salidas.flujo.estado_fuentes", return_value=estado):
            codigo, out, _ = correr(["fuentes"])
        self.assertEqual(codigo, 0)
        self.assertIn("falta MARKETCHECK_API_KEY", out)
        self.assertIn("[sí] ebay", out)
        self.assertIn("Discord", out)
        self.assertIn("faltan TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID", out)
        self.assertNotIn("FALSO-cli", out)

    def test_registrar_y_listar(self):
        self.base.guardados.append(anuncio("1"))
        self.base.evaluaciones.append(evaluacion("falsa:1", ganancia=1200.0))
        self.assertEqual(correr(["registrar", "compra", "falsa:1", "1800", "--fecha", "2026-12-01"])[0], 0)
        self.assertEqual(correr(["registrar", "venta", "falsa:1", "3600", "--fecha", "2026-12-20",
                                 "--notas", "contado"])[0], 0)
        self.assertEqual(self.base.trans[0], ("falsa:1", "compra", 1800.0, "2026-12-01", ""))
        codigo, out, _ = correr(["registrar", "--lista"])
        self.assertEqual(codigo, 0)
        self.assertIn("ganancia real $1,800", out)
        self.assertIn("estimada $1,200", out)

    def test_registrar_venta_avisa_la_ley_de_texas(self):
        salidas = []
        for i in range(1, 5):
            codigo, out, _ = correr(["registrar", "venta", f"falsa:{i}", "3000", "--fecha", "2026-03-0" + str(i)])
            self.assertEqual(codigo, 0)
            salidas.append(out)
        self.assertNotIn("503.024", salidas[1])
        self.assertIn("ATENCIÓN", salidas[2])
        self.assertIn("§503.024", salidas[2])
        self.assertIn("¡CUIDADO!", salidas[3])
        self.assertIn("https://texas.public.law/", salidas[3])

    def test_limpiar_demo_confirma_antes_de_borrar(self):
        self.base.guardados += [anuncio("d1", fuente="demo"), anuncio("d2", fuente="demo"), anuncio("real")]
        self.base.trans.append(("demo:d1", "compra", 100.0, "2026-01-01", ""))
        entrada = io.StringIO("")  # no es una terminal: sin --si no borra
        with mock.patch.object(sys, "stdin", entrada):
            codigo, out, err = correr(["limpiar-demo"])
        self.assertEqual(codigo, 2)
        self.assertIn("Se van a borrar 2", out)
        self.assertIn("--si", err)
        self.assertEqual(len(self.base.guardados), 3)

        tty = mock.Mock(isatty=lambda: True)
        with mock.patch.object(sys, "stdin", tty), mock.patch("builtins.input", return_value="n"):
            codigo, out, _ = correr(["limpiar-demo"])
        self.assertIn("No se borró nada", out)
        self.assertEqual(len(self.base.guardados), 3)

        # "< nul" en Windows: parece terminal pero input() da EOF -> no borra ni explota
        with mock.patch.object(sys, "stdin", tty), mock.patch("builtins.input", side_effect=EOFError):
            codigo, out, _ = correr(["limpiar-demo"])
        self.assertEqual(codigo, 0)
        self.assertIn("No se borró nada", out)
        self.assertEqual(len(self.base.guardados), 3)

        codigo, out, _ = correr(["limpiar-demo", "--si"])
        self.assertEqual(codigo, 0)
        self.assertIn("se borraron 2", out)
        self.assertEqual([a.clave for a in self.base.guardados], ["falsa:real"])
        self.assertEqual(len(self.base.trans), 1)  # las compras y ventas no se tocan

        codigo, out, _ = correr(["limpiar-demo", "--si"])
        self.assertIn("No hay anuncios de demo", out)

    def test_registrar_valida(self):
        codigo, _, err = correr(["registrar", "compra", "falsa:1", "-5"])
        self.assertEqual(codigo, 2)
        codigo, _, err = correr(["registrar", "compra", "falsa:1", "10", "--fecha", "ayer"])
        self.assertEqual(codigo, 2)
        self.assertIn("Fecha", err)
        self.assertEqual(self.base.trans, [])

    def test_evaluar_texto_desde_archivo(self):
        def evaluar_texto(texto, url, config, secretos, base, enriquecer=True, **kw):
            a = anuncio("m1", fuente="manual", titulo=texto.splitlines()[0], texto=texto, url=url)
            return a, evaluacion(a.clave, puntaje=81, ganancia=1700.0)

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch("cazacarros.salidas.flujo.evaluar_texto", side_effect=evaluar_texto) as ev:
            ruta = Path(tmp) / "anuncio.txt"
            ruta.write_text("2008 Honda Civic LX $2,200\nruns great, clean title", encoding="utf-8")
            codigo, out, _ = correr(["evaluar-texto", str(ruta), "--url", "https://houston.craigslist.org/cto/d/1.html",
                                     "--sin-nhtsa"])
        self.assertEqual(codigo, 0)
        self.assertEqual(ev.call_args.kwargs["enriquecer"], False)
        self.assertEqual(ev.call_args.args[1], "https://houston.craigslist.org/cto/d/1.html")
        self.assertIn("Puntaje: 81/100", out)
        self.assertIn("Ganancia estimada: $1,700", out)
        self.assertIn("[ ] Mirar el título", out)

    def test_evaluar_texto_con_bom_comparables_y_subasta(self):
        recibido = {}

        def evaluar_texto(texto, url, config, secretos, base, enriquecer=True, **kw):
            recibido.update(texto=texto, **kw)
            a = anuncio("m3", fuente="manual", titulo=texto.splitlines()[0], texto=texto)
            return a, evaluacion(a.clave, n_comparables=len(kw.get("comparables") or []), puntaje=69)

        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch("cazacarros.salidas.flujo.evaluar_texto", side_effect=evaluar_texto):
            ruta = Path(tmp) / "bom.txt"
            ruta.write_bytes("\ufeff2009 Mazda 3 hatchback $900\nruns".encode("utf-8"))  # como lo guarda el Bloc de notas
            codigo, out, _ = correr(["evaluar-texto", str(ruta), "--comparables", "3,500, 4200 $3900", "--valor", "4000",
                                     "--subasta", "iaa", "--puja", "900"])
            self.assertEqual(codigo, 0)
            self.assertTrue(recibido["texto"].startswith("2009 Mazda"))
            self.assertEqual(recibido["comparables"], [3500.0, 4200.0, 3900.0, 4000.0])
            self.assertEqual(recibido["subasta"], {"tipo": "iaa", "puja": 900.0})
            self.assertTrue(out.startswith("2009 Mazda"))
            self.assertNotIn("Ojo: con menos de", out)  # 4 comparables: no avisa

            codigo, out, _ = correr(["evaluar-texto", str(ruta)])
            self.assertIsNone(recibido["comparables"])
            self.assertIsNone(recibido["subasta"])
            self.assertIn("--comparables", out)        # sin comparables: explica el tope y cómo cargarlos

            codigo, _, err = correr(["evaluar-texto", str(ruta), "--comparables", "50"])
            self.assertEqual(codigo, 2)
            self.assertIn("Comparables", err)

    def test_evaluar_texto_desde_stdin_y_vacio(self):
        def evaluar_texto(texto, url, config, secretos, base, enriquecer=True, **kw):
            a = anuncio("m2", fuente="manual", titulo="Corolla", texto=texto)
            return a, evaluacion(a.clave, descartado=True, motivos_descarte=["título salvage"], puntaje=0)

        entrada = io.TextIOWrapper(io.BytesIO("2007 Corolla salvage title $900 – ñandú".encode("utf-8")),
                                   encoding="utf-8")
        with mock.patch("cazacarros.salidas.flujo.evaluar_texto", side_effect=evaluar_texto) as ev, \
                mock.patch.object(sys, "stdin", entrada):
            codigo, out, _ = correr(["evaluar-texto"])
        self.assertEqual(codigo, 0)
        self.assertIn("ñandú", ev.call_args.args[0])
        self.assertIn("DESCARTADO: título salvage", out)

        vacio = io.TextIOWrapper(io.BytesIO(b"   "), encoding="utf-8")
        with mock.patch.object(sys, "stdin", vacio):
            codigo, _, err = correr(["evaluar-texto"])
        self.assertEqual(codigo, 2)

    def test_sin_comando_carga_demo_si_vacia_y_abre_el_panel(self):
        with mock.patch("cazacarros.salidas.flujo.cargar_demo") as cargar, \
                mock.patch("cazacarros.salidas.panel.servidor.correr", return_value=0) as correr_panel:
            codigo, _, _ = correr([])
        self.assertEqual(codigo, 0)
        cargar.assert_called_once()
        self.assertEqual(correr_panel.call_args.kwargs["puerto"], 8766)
        self.assertTrue(correr_panel.call_args.kwargs["abrir"])

    def test_demo_si_vacia_no_pisa(self):
        self.base.guardados.append(anuncio("ya"))
        with mock.patch("cazacarros.salidas.flujo.cargar_demo") as cargar:
            codigo, out, _ = correr(["demo", "--si-vacia"])
        self.assertEqual(codigo, 0)
        cargar.assert_not_called()
        self.assertIn("ya tiene anuncios", out)


class FuenteFalsa:
    def __init__(self, nombre, ok=True, anuncios=(), error=None):
        self.nombre, self.ok, self.anuncios, self.error = nombre, ok, list(anuncios), error

    def disponible(self, secretos):
        return (self.ok, "lista" if self.ok else f"falta {self.nombre.upper()}_API_KEY")

    def buscar(self, config, secretos):
        if self.error:
            raise self.error
        return list(self.anuncios)


def nucleo_falso():
    """Módulos del núcleo simulados (solo dentro de esta prueba)."""
    def evaluar(a, config, secretos, base=None, enriquecer=True):
        bueno = a.id_fuente == "bueno"
        return evaluacion(a.clave, puntaje=90 if bueno else 30, ganancia=2000.0 if bueno else 100.0)

    def deduplicar(anuncios):
        vistos, salida = set(), []
        for a in anuncios:
            if a.clave not in vistos:
                vistos.add(a.clave)
                salida.append(a)
        return salida

    return {
        "cazacarros.normalizar": types.SimpleNamespace(normalizar=lambda a: a),
        "cazacarros.duplicados": types.SimpleNamespace(deduplicar=deduplicar),
        "cazacarros.evaluar": types.SimpleNamespace(evaluar=evaluar),
        "cazacarros.fuentes": types.SimpleNamespace(todas=None),
    }


class TestFlujoBuscar(unittest.TestCase):
    def test_buscar_completo_con_dry_run(self):
        modulos = nucleo_falso()
        modulos["cazacarros.fuentes"].todas = lambda: [
            FuenteFalsa("sinclave", ok=False),
            FuenteFalsa("rota", error=RuntimeError(f"explotó con {SECRETO}")),
            FuenteFalsa("buena", anuncios=[anuncio("bueno"), anuncio("malo"), anuncio("bueno")]),
        ]
        sesiones = []

        @contextlib.contextmanager
        def sesion(config):
            s = SimpleNamespace(resumen=lambda: {"llamadas": 3, "max_llamadas": 100})
            sesiones.append(s)
            yield s

        mc_falso = types.SimpleNamespace(
            sesion=sesion, informe_llamadas=lambda r: f"Marketcheck: {r['llamadas']} de {r['max_llamadas']} llamadas")
        modulos["cazacarros.fuentes"].marketcheck = mc_falso
        modulos["cazacarros.fuentes.marketcheck"] = mc_falso
        base = BaseFalsa()
        base.purgar_vencidos = mock.Mock(return_value=2)
        secretos = {"DISCORD_WEBHOOK_URL": SECRETO}
        config = {"db": ":memory:", "ganancia_min": 800, "puntaje_alerta_min": 70}
        with mock.patch.dict(sys.modules, modulos), \
                mock.patch("cazacarros.salidas.alertas.urllib.request.urlopen") as urlopen:
            r = flujo.buscar(config, secretos, base, dry_run=True, decir=lambda *_: None)
        urlopen.assert_not_called()
        base.purgar_vencidos.assert_called_once()  # lo vencido (eBay > 6 h) se borra antes de buscar
        self.assertEqual(r["purgados"], 2)
        self.assertEqual(len(sesiones), 1)                     # una sola sesión de Marketcheck por búsqueda
        self.assertEqual(r["marketcheck"], "Marketcheck: 3 de 100 llamadas")  # el informe sale al final
        self.assertEqual(r["encontrados"], 3)
        self.assertEqual(r["unicos"], 2)
        self.assertEqual(len(base.evaluaciones), 2)
        self.assertEqual([a.clave for a, _ in r["evaluados"]], ["falsa:bueno", "falsa:malo"])
        self.assertTrue(r["fuentes"]["sinclave"].startswith("no disponible"))
        self.assertEqual(len(r["alertas"]), 1)            # solo el que pasa el umbral
        self.assertIn("prueba, no se mandó", r["alertas"][0])
        todo = repr(r["fuentes"]) + repr(r["errores"]) + repr(r["alertas"])
        self.assertNotIn("FALSO-cli", todo)

    def test_pasa_umbral(self):
        cfg = {"ganancia_min": 800, "puntaje_alerta_min": 70}
        self.assertTrue(flujo.pasa_umbral(evaluacion("x", puntaje=70, ganancia=800.0), cfg))
        self.assertFalse(flujo.pasa_umbral(evaluacion("x", puntaje=69, ganancia=5000.0), cfg))
        self.assertFalse(flujo.pasa_umbral(evaluacion("x", puntaje=95, ganancia=799.0), cfg))
        self.assertFalse(flujo.pasa_umbral(evaluacion("x", puntaje=95, ganancia=3000.0, descartado=True), cfg))
        self.assertFalse(flujo.pasa_umbral(evaluacion("x", puntaje=95, ganancia=None), cfg))


NUCLEO = all(importlib.util.find_spec(f"cazacarros.{m}") for m in
             ("modelos", "config", "db", "evaluar", "normalizar", "duplicados"))


@unittest.skipUnless(NUCLEO, "falta el núcleo de Cris 2 (modelos, config, db, evaluar...)")
class TestDemoReal(unittest.TestCase):
    """Integración con el núcleo real: carga la demo en una base temporal y la sirve el panel."""

    def test_demo_y_panel(self):
        import threading
        import urllib.request
        import json
        from cazacarros.config import cargar_config
        from cazacarros.salidas.panel import servidor

        with tempfile.TemporaryDirectory() as tmp:
            config = cargar_config(None)
            config["db"] = str(Path(tmp) / "prueba.db")
            base = flujo.abrir_base(config)
            try:
                self.assertTrue(flujo.base_vacia(base))
                with mock.patch("urllib.request.urlopen", side_effect=AssertionError("la demo no usa internet")):
                    n = flujo.cargar_demo(config, base, decir=lambda *_: None)
                self.assertFalse(flujo.base_vacia(base))
                filas = flujo.filas_de_base(base)
            finally:
                flujo.cerrar_base(base)
            self.assertGreaterEqual(n, 21)          # 21 del archivo de demo + los ejemplos de tests/fixtures
            self.assertEqual(len(filas), n)
            por_id = {f["anuncio"]["id_fuente"]: f for f in filas}
            for id_ in ("demo-07", "demo-08", "demo-09", "demo-10"):  # salvage, agua, estafa, pickup
                self.assertTrue(por_id[id_]["evaluacion"]["descartado"], id_)
            self.assertFalse(por_id["demo-01"]["evaluacion"]["descartado"])

            ctx = servidor.contexto_real(config, {}, enriquecer=False)
            srv = servidor.crear_servidor(ctx, 0)
            hilo = threading.Thread(target=srv.serve_forever, daemon=True)
            hilo.start()
            try:
                puerto = srv.server_address[1]
                with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/anuncios?ocultar_descartados=1") as r:
                    d = json.loads(r.read())
                self.assertGreater(d["mostrados"], 0)
                self.assertTrue(all(not f["evaluacion"]["descartado"] for f in d["anuncios"]))
                with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/anuncio?clave=demo%3Ademo-01") as r:
                    det = json.loads(r.read())
                self.assertGreaterEqual(len(det["historial"]), 2)

                def post(ruta, datos):
                    req = urllib.request.Request(f"http://127.0.0.1:{puerto}{ruta}", method="POST",
                                                 data=json.dumps(datos).encode(),
                                                 headers={"Content-Type": "application/json"})
                    with urllib.request.urlopen(req) as r:
                        return json.loads(r.read())

                # compras y ventas reales contra la base real (tipos que acepta db.Base)
                for tipo, monto in (("compra", 1900), ("otro", 128), ("reparacion", 60), ("venta", 3800)):
                    post("/api/transaccion", {"clave": "demo:demo-01", "tipo": tipo, "monto": monto,
                                              "fecha": "2026-12-20"})
                with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/transacciones") as r:
                    t = json.loads(r.read())
                self.assertEqual(t["resumen"][0]["ganancia_real"], 1712.0)
                self.assertIsNotNone(t["resumen"][0]["ganancia_estimada"])

                # modo manual con el conversor real de Cris 3 y la evaluación real (sin NHTSA)
                f = post("/api/manual", {"texto": "2008 Toyota Corolla LE automatic 150k miles clean title "
                                                   "runs good needs brakes $1,950 obo",
                                         "url": "https://houston.craigslist.org/cto/d/houston-corolla/7801234567.html"})
                self.assertEqual(f["clave"], "craigslist:7801234567")
                self.assertEqual(f["anuncio"]["precio"], 1950.0)
                self.assertIsNotNone(f["evaluacion"]["puntaje"])

                # subasta pegada a mano con comparables que vio el usuario: cobra tarifas y usa esos precios
                s = post("/api/manual", {"texto": "2009 Toyota Corolla LE automatic 140k miles runs and drives "
                                                   "clean title", "es_subasta": True, "tipo_subasta": "copart",
                                         "puja": 1200, "comparables": "4,600, 4800, 5000"})
                self.assertTrue(s["anuncio"]["es_subasta"])
                self.assertEqual(s["anuncio"]["precio"], 1200.0)
                self.assertEqual(s["evaluacion"]["n_comparables"], 3)
                self.assertEqual(s["evaluacion"]["valor_reventa"], 4800.0)
                self.assertGreater(s["evaluacion"]["costos"]["tarifas_subasta"], 0)

                # quitar la demo con la base real: quedan el anuncio manual y las compras/ventas
                self.assertEqual(post("/api/limpiar-demo", {"confirmar": True})["borrados"], n)
                with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/anuncios") as r:
                    d = json.loads(r.read())
                self.assertEqual({x["clave"] for x in d["anuncios"]}, {"craigslist:7801234567", s["clave"]})
                self.assertEqual(d["demo"], 0)
                with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/transacciones") as r:
                    self.assertEqual(len(json.loads(r.read())["transacciones"]), 4)
            finally:
                srv.shutdown()
                srv.server_close()


class TestConfigRota(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("cazacarros.config"), "falta config.py")
    def test_config_mal_escrita_da_mensaje_en_espanol_sin_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "config.toml"
            ruta.write_text('zip = "77001"\nradio_millas = = 50\n', encoding="utf-8")
            codigo, out, err = correr(["--config", str(ruta), "fuentes"])
        self.assertEqual(codigo, 1)
        self.assertIn("No se pudo leer la configuración", err)
        self.assertIn("config.toml", err)
        self.assertNotIn("Traceback", err + out)

    def test_otros_valueerror_no_se_esconden(self):
        with mock.patch("cazacarros.cli._cargar", side_effect=ValueError("otro error")), \
                self.assertRaises(ValueError):
            correr(["fuentes"])


class TestEjecutable(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("cazacarros.config"), "falta config.py")
    def test_en_el_exe_base_config_y_env_van_al_lado_del_exe(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, ".env").write_text(f"DISCORD_WEBHOOK_URL={SECRETO}\n", encoding="utf-8")
            Path(tmp, "config.toml").write_text('zip = "77084"\n', encoding="utf-8")
            with mock.patch.object(sys, "frozen", True, create=True), \
                    mock.patch.object(sys, "executable", str(Path(tmp) / "cazacarros.exe")), \
                    mock.patch.dict(os.environ, {"DISCORD_WEBHOOK_URL": ""}):
                config, secretos = cli._cargar(SimpleNamespace(config=None))
        self.assertEqual(Path(config["db"]), Path(tmp).resolve() / "cazacarros.db")
        self.assertEqual(config["zip"], "77084")
        self.assertEqual(secretos.get("DISCORD_WEBHOOK_URL"), SECRETO)


if __name__ == "__main__":
    unittest.main()
