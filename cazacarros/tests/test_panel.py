"""Pruebas del panel web: levanta el servidor en un puerto libre con una base falsa (sin red, sin núcleo)."""
import http.client
import json
import re
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

from cazacarros.salidas import filas
from cazacarros.salidas.panel import servidor

PAGINA = Path(servidor.__file__).with_name("pagina.html")


def anuncio(id_, **kw):
    d = dict(fuente="marketcheck", id_fuente=id_, url=f"https://ejemplo.com/{id_}", titulo=f"Carro {id_}",
             texto="texto", precio=2000.0, anio=2008, marca="Honda", modelo="Civic", version=None, millaje=150000,
             transmision="automatica", carroceria="sedan", vin=None, zip="77001", distancia_millas=10.0,
             dias_publicado=5, fotos=[], vendedor="particular", estado_titulo="limpio", es_subasta=False,
             fecha_visto="2026-12-20T10:00:00", datos_extra={})
    d.update(kw)
    d["clave"] = f"{d['fuente']}:{d['id_fuente']}"
    return SimpleNamespace(**d)


def evaluacion(clave, **kw):
    d = dict(clave=clave, descartado=False, motivos_descarte=[], senales_positivas=[], senales_riesgo=[],
             fallas_detectadas=[], reparacion_estimada=100.0, valor_reventa=5000.0, n_comparables=4,
             costos={"impuesto": 125.0, "titulo_registro": 100.0, "tarifas_subasta": 0.0}, ganancia=1500.0,
             puntaje=60, desglose_puntaje={"ganancia": 30.0, "riesgo": -5.0}, oferta_sugerida=1700.0,
             explicacion="Explicación de prueba.", checklist=["Revisar título"], recalls=[], vin_decodificado={})
    d.update(kw)
    return SimpleNamespace(**d)


class BaseFalsa:
    def __init__(self):
        self.filas = {}
        self.historial = {}
        self.trans = []

    def poner(self, a, ev):
        self.filas[a.clave] = (a, ev)

    def listar(self, orden="puntaje", filtros=None):
        return list(self.filas.values())

    def politica(self, fuente):
        return {"marketcheck": "solo_evaluacion", "ebay": "6h"}.get(fuente, "completo")

    def borrar_fuente(self, fuente):
        claves = [c for c in self.filas if c.startswith(fuente + ":")]
        for c in claves:
            del self.filas[c]
        return len(claves)

    def ventas_en_anio(self, anio=None):
        return len({t["clave"] for t in self.trans if t["tipo"] == "venta" and t["fecha"][:4] == str(anio)})

    def historial_precios(self, clave):
        return self.historial.get(clave, [])

    def guardar_anuncio(self, a):
        self.historial.setdefault(a.clave, []).append({"fecha": a.fecha_visto, "precio": a.precio})

    def guardar_evaluacion(self, ev):
        pass

    def registrar_transaccion(self, clave, tipo, monto, fecha, notas):
        self.trans.append({"clave": clave, "tipo": tipo, "monto": monto, "fecha": fecha, "notas": notas})

    def transacciones(self):
        return list(self.trans)


def armar_base():
    b = BaseFalsa()
    b.poner(anuncio("a1", precio=2200.0, transmision="manual", titulo="<img src=x onerror=alert(1)>"),
            evaluacion("marketcheck:a1", puntaje=88, ganancia=2400.0))
    b.poner(anuncio("a2", precio=1900.0), evaluacion("marketcheck:a2", puntaje=70, ganancia=900.0))
    b.poner(anuncio("a3", precio=2500.0, fuente="ebay"), evaluacion("ebay:a3", puntaje=40, ganancia=300.0))
    b.poner(anuncio("a4", precio=1500.0), evaluacion("marketcheck:a4", descartado=True, puntaje=0, ganancia=2000.0,
                                                     motivos_descarte=["título salvage"]))
    # fila con la forma real de db.listar (dict plano + anidados) y vencida (eBay de más de 6 h)
    v = anuncio("v1", fuente="ebay", precio=1800.0)
    b.filas["ebay:v1"] = {"clave": "ebay:v1", "vencido": True, "anuncio": dict(vars(v)),
                          "evaluacion": dict(vars(evaluacion("ebay:v1", puntaje=95, ganancia=2500.0)))}
    b.historial["marketcheck:a1"] = [{"fecha": "2026-12-01", "precio": 2700.0}, {"fecha": "2026-12-10", "precio": 2200.0}]
    return b


class TestPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = armar_base()
        cls.evaluados = []

        def evaluar_texto(texto, url, base, **opciones):
            cls.opciones = opciones
            if "romper" in texto:
                raise ValueError("No pude leer el anuncio")
            a = anuncio("m1", fuente="manual", titulo=texto.splitlines()[0][:80], texto=texto, url=url, precio=1800.0)
            ev = evaluacion(a.clave, puntaje=77, ganancia=1600.0)
            base.guardar_anuncio(a)
            base.poner(a, ev)
            cls.evaluados.append((texto, url))
            return a, ev

        config = {"zip": "77001", "radio_millas": 50, "precio_max": 2500, "ganancia_min": 800}
        secretos = {"DISCORD_WEBHOOK_URL": "https://discord.com/api/webhooks/0/FALSO-panel"}  # falso a propósito
        cls.ctx = servidor.Contexto(config, secretos, lambda: cls.base, evaluar_texto)
        cls.srv = servidor.crear_servidor(cls.ctx, 0)
        cls.puerto = cls.srv.server_address[1]
        cls.hilo = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.hilo.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def pedir(self, metodo, ruta, cuerpo=None, headers=None, crudo=None):
        con = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        h = {"Host": f"127.0.0.1:{self.puerto}"}
        datos = None
        if cuerpo is not None:
            datos = json.dumps(cuerpo).encode("utf-8")
            h["Content-Type"] = "application/json"
        if crudo is not None:
            datos = crudo
        h.update(headers or {})
        con.request(metodo, ruta, body=datos, headers=h)
        r = con.getresponse()
        contenido = r.read()
        con.close()
        return r, contenido

    def pedir_json(self, metodo, ruta, cuerpo=None, headers=None):
        r, c = self.pedir(metodo, ruta, cuerpo, headers)
        return r.status, json.loads(c.decode("utf-8"))

    # --- página
    def test_pagina_y_cabeceras_de_seguridad(self):
        r, c = self.pedir("GET", "/")
        self.assertEqual(r.status, 200)
        self.assertIn("text/html", r.getheader("Content-Type"))
        csp = r.getheader("Content-Security-Policy")
        self.assertIn("script-src 'sha256-", csp)
        self.assertNotIn("unsafe-inline' ;", csp)
        self.assertNotIn("script-src 'unsafe-inline'", csp)
        self.assertEqual(r.getheader("X-Frame-Options"), "DENY")
        self.assertIn("cazacarros", c.decode("utf-8"))

    def test_la_pagina_no_usa_innerhtml_ni_parecidos(self):
        html = PAGINA.read_text(encoding="utf-8")
        for prohibido in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(",
                          "new Function"):
            self.assertFalse(prohibido in html, f"la página usa {prohibido}")
        self.assertNotRegex(html, r"\son[a-z]+=\"")  # sin onclick="..." (la CSP los bloquearía igual)

    def test_hash_de_la_csp_coincide_con_el_script(self):
        import base64
        import hashlib
        html = PAGINA.read_text(encoding="utf-8")
        scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
        self.assertEqual(len(scripts), 1)
        h = base64.b64encode(hashlib.sha256(scripts[0].encode("utf-8")).digest()).decode()
        r, _ = self.pedir("GET", "/")
        self.assertIn(f"'sha256-{h}'", r.getheader("Content-Security-Policy"))

    def test_resumen_no_muestra_secretos(self):
        r, c = self.pedir("GET", "/api/resumen")
        texto = c.decode("utf-8")
        self.assertNotIn("FALSO-panel", texto)
        self.assertNotIn("webhooks", texto)
        self.assertEqual(json.loads(texto)["canales"], {"discord": True, "telegram": False})

    # --- lista y filtros
    def claves(self, query=""):
        st, d = self.pedir_json("GET", "/api/anuncios" + query)
        self.assertEqual(st, 200)
        return [f["clave"] for f in d["anuncios"]]

    def test_lista_ordenada_por_puntaje_y_descartados_al_final(self):
        cl = self.claves()
        self.assertEqual(cl[:3], ["marketcheck:a1", "marketcheck:a2", "ebay:a3"])
        self.assertEqual(cl[-1], "marketcheck:a4")

    def test_filtros(self):
        self.assertNotIn("marketcheck:a4", self.claves("?ocultar_descartados=1"))
        self.assertEqual(self.claves("?puntaje_min=65&ocultar_descartados=1"), ["marketcheck:a1", "marketcheck:a2"])
        self.assertEqual(set(self.claves("?precio_max=2000")), {"marketcheck:a2", "marketcheck:a4"} |
                         ({"manual:m1"} if "manual:m1" in self.base.filas else set()))
        self.assertEqual(self.claves("?ganancia_min=2000&ocultar_descartados=1"), ["marketcheck:a1"])
        self.assertEqual(self.claves("?fuente=ebay"), ["ebay:a3"])
        self.assertEqual(self.claves("?manual=1"), ["marketcheck:a1"])
        self.assertEqual(self.claves("?puntaje_min=abc&ocultar_descartados=1")[:1], ["marketcheck:a1"])  # basura = sin filtro

    def test_vencidos_ocultos_por_defecto(self):
        self.assertNotIn("ebay:v1", self.claves())
        cl = self.claves("?mostrar_vencidos=1")
        self.assertEqual(cl[0], "ebay:v1")  # puntaje 95: primero cuando se muestra
        _, d = self.pedir_json("GET", "/api/anuncios?mostrar_vencidos=1")
        self.assertTrue(d["anuncios"][0]["vencido"])
        self.assertEqual(d["vencidos"], 1)

    def test_politica_de_cada_fuente_viaja_al_panel(self):
        _, d = self.pedir_json("GET", "/api/anuncios?mostrar_vencidos=1")
        pol = {f["clave"]: f["politica"] for f in d["anuncios"]}
        self.assertEqual(pol["marketcheck:a1"], "solo_evaluacion")
        self.assertEqual(pol["ebay:v1"], "6h")

    def test_limpiar_demo_pide_confirmacion(self):
        self.base.poner(anuncio("d1", fuente="demo"), evaluacion("demo:d1"))
        _, d = self.pedir_json("GET", "/api/anuncios")
        self.assertEqual(d["demo"], 1)
        st, _ = self.pedir_json("POST", "/api/limpiar-demo", {})
        self.assertEqual(st, 400)
        st, _ = self.pedir_json("POST", "/api/limpiar-demo", {"confirmar": "si"})
        self.assertEqual(st, 400)
        self.assertIn("demo:d1", self.base.filas)
        st, d = self.pedir_json("POST", "/api/limpiar-demo", {"confirmar": True})
        self.assertEqual((st, d["borrados"]), (200, 1))
        self.assertNotIn("demo:d1", self.base.filas)
        self.assertIn("marketcheck:a1", self.base.filas)

    def test_aviso_de_texas_en_la_tercera_y_cuarta_venta(self):
        self.base.trans.clear()
        self.addCleanup(self.base.trans.clear)
        avisos = []
        for i in range(1, 6):
            st, d = self.pedir_json("POST", "/api/transaccion", {"clave": f"x:{i}", "tipo": "venta", "monto": 3000,
                                                                "fecha": "2026-06-01"})
            self.assertEqual(st, 200)
            avisos.append(d["aviso"] and d["aviso"]["nivel"])
        self.assertEqual(avisos, [None, None, "atencion", "critico", "critico"])
        self.assertIn("§503.024", d["aviso"]["texto"])
        self.assertTrue(d["aviso"]["enlace"].startswith("https://"))
        st, d = self.pedir_json("POST", "/api/transaccion", {"clave": "x:1", "tipo": "compra", "monto": 1,
                                                            "fecha": "2026-06-01"})
        self.assertIsNone(d["aviso"])  # solo las ventas avisan

    def test_resumen_trae_aviso_de_recalls(self):
        _, d = self.pedir_json("GET", "/api/resumen")
        self.assertIn("no por VIN", d["aviso_recalls"]["texto"])
        self.assertEqual(d["aviso_recalls"]["enlace"], "https://www.nhtsa.gov/recalls")
        self.assertIn("aviso_ventas", d)

    def test_fuentes_para_el_filtro(self):
        _, d = self.pedir_json("GET", "/api/anuncios")
        self.assertIn("ebay", d["fuentes"])
        self.assertIn("marketcheck", d["fuentes"])

    def test_datos_peligrosos_viajan_como_texto(self):
        _, d = self.pedir_json("GET", "/api/anuncios")
        self.assertEqual(d["anuncios"][0]["anuncio"]["titulo"], "<img src=x onerror=alert(1)>")

    # --- detalle
    def test_detalle_con_historial(self):
        st, d = self.pedir_json("GET", "/api/anuncio?clave=marketcheck%3Aa1")
        self.assertEqual(st, 200)
        self.assertEqual([h["precio"] for h in d["historial"]], [2700.0, 2200.0])
        self.assertEqual(d["evaluacion"]["checklist"], ["Revisar título"])

    def test_detalle_inexistente(self):
        st, d = self.pedir_json("GET", "/api/anuncio?clave=nada%3A1")
        self.assertEqual(st, 404)
        st, _ = self.pedir_json("GET", "/api/anuncio")
        self.assertEqual(st, 400)

    def test_ruta_inexistente(self):
        st, _ = self.pedir_json("GET", "/../../etc/passwd")
        self.assertEqual(st, 404)

    # --- modo manual
    def test_post_manual_evalua_guarda_y_devuelve(self):
        st, d = self.pedir_json("POST", "/api/manual", {"texto": "2007 Toyota Corolla $1,800\nruns good",
                                                         "url": "https://houston.craigslist.org/cto/d/x/7800000000.html"})
        self.assertEqual(st, 200, d)
        self.assertEqual(d["clave"], "manual:m1")
        self.assertEqual(d["evaluacion"]["puntaje"], 77)
        self.assertIn("manual:m1", self.claves())

    def test_post_manual_validaciones(self):
        st, d = self.pedir_json("POST", "/api/manual", {"texto": "   ", "url": ""})
        self.assertEqual(st, 400)
        st, d = self.pedir_json("POST", "/api/manual", {"texto": "hola", "url": "javascript:alert(1)"})
        self.assertEqual(st, 400)
        st, d = self.pedir_json("POST", "/api/manual", {"texto": 123})
        self.assertEqual(st, 400)
        st, d = self.pedir_json("POST", "/api/manual", {"texto": "x" * 20_001})
        self.assertEqual(st, 413)
        st, d = self.pedir_json("POST", "/api/manual", {"texto": "romper esto"})
        self.assertEqual(st, 400)
        self.assertIn("No pude leer", d["error"])

    def test_post_manual_subasta_y_comparables(self):
        st, d = self.pedir_json("POST", "/api/manual", {
            "texto": "2008 Civic subasta", "es_subasta": True, "tipo_subasta": "copart", "puja": "1200",
            "comparables": "3,500 4200, $3,900", "valor": "4000"})
        self.assertEqual(st, 200, d)
        self.assertEqual(self.opciones["subasta"], {"tipo": "copart", "puja": 1200.0})
        self.assertEqual(self.opciones["comparables"], [3500.0, 4200.0, 3900.0, 4000.0])
        st, d = self.pedir_json("POST", "/api/manual", {"texto": "2008 Civic", "es_subasta": False,
                                                         "tipo_subasta": "copart", "puja": "1200",
                                                         "comparables": "", "valor": ""})
        self.assertEqual(st, 200, d)
        self.assertEqual(self.opciones, {"subasta": None, "comparables": None})
        st, d = self.pedir_json("POST", "/api/manual", {"texto": "x", "comparables": [4000, 4500, 5000]})
        self.assertEqual(self.opciones["comparables"], [4000.0, 4500.0, 5000.0])

    def test_post_manual_valida_subasta_y_comparables(self):
        malos = [
            {"texto": "x", "es_subasta": True, "tipo_subasta": "manheim"},
            {"texto": "x", "es_subasta": True, "tipo_subasta": "iaa", "puja": "mucho"},
            {"texto": "x", "es_subasta": True, "tipo_subasta": "iaa", "puja": -1},
            {"texto": "x", "comparables": "50"},
            {"texto": "x", "comparables": ", ".join(["4000"] * 31)},
            {"texto": "x", "comparables": {"a": 1}},
            {"texto": "x", "valor": "abc"},
            {"texto": "x", "valor": 999999},
        ]
        for m in malos:
            st, _ = self.pedir_json("POST", "/api/manual", m)
            self.assertEqual(st, 400, m)

    def test_post_rechaza_cuerpo_grande(self):
        grande = json.dumps({"texto": "x" * (servidor.MAX_CUERPO + 10)}).encode()
        r, c = self.pedir("POST", "/api/manual", crudo=grande, headers={"Content-Type": "application/json"})
        self.assertEqual(r.status, 413)

    def test_post_exige_json(self):
        r, _ = self.pedir("POST", "/api/manual", crudo=b"texto=hola",
                          headers={"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(r.status, 415)
        r, _ = self.pedir("POST", "/api/manual", crudo=b"{no es json", headers={"Content-Type": "application/json"})
        self.assertEqual(r.status, 400)
        r, _ = self.pedir("POST", "/api/manual", crudo=b"[1,2]", headers={"Content-Type": "application/json"})
        self.assertEqual(r.status, 400)

    def test_solo_localhost(self):
        r, _ = self.pedir("GET", "/api/anuncios", headers={"Host": "malo.example.com"})
        self.assertEqual(r.status, 403)
        r, _ = self.pedir("POST", "/api/transaccion", {"clave": "marketcheck:a1", "tipo": "compra", "monto": 1},
                          headers={"Origin": "https://malo.example.com"})
        self.assertEqual(r.status, 403)
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")

    # --- compras y ventas
    def test_transacciones_y_ganancia_real(self):
        base = self.base
        base.trans.clear()
        for t in ({"clave": "marketcheck:a2", "tipo": "compra", "monto": 1700, "fecha": "2026-12-01"},
                  {"clave": "marketcheck:a2", "tipo": "reparacion", "monto": 150, "fecha": "2026-12-03"},
                  {"clave": "marketcheck:a2", "tipo": "venta", "monto": 3500, "fecha": "2026-12-15", "notas": "contado"}):
            st, d = self.pedir_json("POST", "/api/transaccion", t)
            self.assertEqual(st, 200, d)
        st, d = self.pedir_json("GET", "/api/transacciones")
        self.assertEqual(st, 200)
        self.assertEqual(len(d["transacciones"]), 3)
        r = d["resumen"][0]
        self.assertEqual(r["ganancia_real"], 1650.0)
        self.assertEqual(r["ganancia_estimada"], 900.0)
        self.assertEqual(r["diferencia"], 750.0)

    def test_transaccion_validaciones(self):
        malos = [
            {"clave": "", "tipo": "compra", "monto": 1},
            {"clave": "x:1", "tipo": "regalo", "monto": 1},
            {"clave": "x:1", "tipo": "compra", "monto": -5},
            {"clave": "x:1", "tipo": "compra", "monto": "mucho"},
            {"clave": "x:1", "tipo": "compra", "monto": True},
            {"clave": "x:1", "tipo": "compra", "monto": 1, "fecha": "31/12/2026"},
            {"clave": "x:1", "tipo": "compra", "monto": 1, "fecha": "2026-02-30"},
            {"clave": "x:1", "tipo": "compra", "monto": 1, "notas": "n" * 501},
        ]
        antes = len(self.base.trans)
        for m in malos:
            st, _ = self.pedir_json("POST", "/api/transaccion", m)
            self.assertEqual(st, 400, m)
        self.assertEqual(len(self.base.trans), antes)


class TestAvisos(unittest.TestCase):
    def test_niveles(self):
        from cazacarros.salidas.avisos import aviso_ventas
        self.assertIsNone(aviso_ventas(None))
        self.assertIsNone(aviso_ventas(2))
        self.assertEqual(aviso_ventas(3)["nivel"], "atencion")
        self.assertEqual(aviso_ventas(4)["nivel"], "critico")
        self.assertEqual(aviso_ventas(7, 2026)["nivel"], "critico")
        self.assertIn("2026", aviso_ventas(7, 2026)["resumen"])
        self.assertIn("titulado a tu nombre", aviso_ventas(3)["texto"])


class TestFilas(unittest.TestCase):
    def test_fila_plana_con_json_en_texto(self):
        plana = {"clave": "ebay:9", "fuente": "ebay", "id_fuente": "9", "titulo": "Mazda 3", "precio": 2100,
                 "fotos": '["https://x/1.jpg"]', "puntaje": 70, "descartado": 0, "motivos_descarte": "[]",
                 "costos": '{"impuesto": 131.25}', "ganancia": 1000}
        f = filas.normalizar_fila(plana)
        self.assertEqual(f["clave"], "ebay:9")
        self.assertEqual(f["anuncio"]["fotos"], ["https://x/1.jpg"])
        self.assertEqual(f["evaluacion"]["costos"], {"impuesto": 131.25})
        self.assertIs(f["evaluacion"]["descartado"], False)

    def test_fila_anidada_y_sin_evaluar(self):
        f = filas.normalizar_fila({"anuncio": {"fuente": "manual", "id_fuente": "z", "precio": 100}, "evaluacion": None})
        self.assertEqual(f["clave"], "manual:z")
        self.assertIsNone(f["evaluacion"])
        self.assertEqual(f["anuncio"]["fotos"], [])

    def test_historial_en_tuplas(self):
        h = filas.normalizar_historial([("2026-12-02", 2500), ("2026-12-01", 2600.0)])
        self.assertEqual(h, [{"fecha": "2026-12-01", "precio": 2600.0}, {"fecha": "2026-12-02", "precio": 2500.0}])


if __name__ == "__main__":
    unittest.main()
