"""
Consola de cazacarros.

    python -m cazacarros                      abre el panel (y carga la demo si la base está vacía)
    python -m cazacarros fuentes              qué fuentes están disponibles y qué clave falta
    python -m cazacarros buscar [--dry-run]   busca, evalúa, guarda y avisa las mejores
    python -m cazacarros evaluar-texto [ARCHIVO] [--url URL]   evalúa un anuncio pegado (archivo o stdin)
    python -m cazacarros panel [--puerto 8766] [--no-abrir]
    python -m cazacarros registrar compra|reparacion|otro|venta CLAVE MONTO [--fecha AAAA-MM-DD] [--notas ...]
    python -m cazacarros registrar --lista
    python -m cazacarros demo [--si-vacia]    carga anuncios ficticios para ver el panel sin claves
    python -m cazacarros limpiar-demo [--si]  borra los anuncios ficticios (pide confirmación)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _dinero(x) -> str:
    from .salidas.alertas import _dinero as d
    return d(x)


def _carpeta_exe() -> Path | None:
    """Carpeta del .exe (PyInstaller) o None si se corre con Python."""
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else None


def _cargar(args):
    from . import config as cfg

    exe = _carpeta_exe()
    if exe is None:
        return cfg.cargar_config(args.config), cfg.cargar_secretos()
    # En el .exe el paquete vive en una carpeta temporal que se borra al cerrar: config.toml, .env y la base
    # van al lado del ejecutable. Los datos que trae adentro (tabla de fallas) se siguen leyendo de adentro.
    ruta = args.config or (str(exe / "config.toml") if (exe / "config.toml").is_file() else None)
    config = cfg.cargar_config(ruta)
    interno = str(cfg.RAIZ)
    if str(config.get("db", "")).startswith(interno):
        config["db"] = str(exe / Path(config["db"]).relative_to(interno))
    return config, cfg.cargar_secretos(str(exe / ".env"))


def _g(obj, nombre, defecto=None):
    from .salidas.alertas import _get
    return _get(obj, nombre, defecto)


# ----------------------------------------------------------------------------- comandos

def cmd_fuentes(args) -> int:
    from .salidas import flujo
    from .salidas.alertas import canales_configurados

    config, secretos = _cargar(args)
    print("Fuentes de anuncios:")
    for nombre, ok, msg in flujo.estado_fuentes(secretos):
        print(f"  [{'sí' if ok else 'no'}] {nombre:<14} {msg}")
    print("  [sí] manual         siempre: pegá el texto en el panel o usá «evaluar-texto»")
    canales = canales_configurados(secretos)
    print("Alertas:")
    print(f"  [{'sí' if canales['discord'] else 'no'}] Discord        "
          f"{'configurado' if canales['discord'] else 'falta DISCORD_WEBHOOK_URL'}")
    print(f"  [{'sí' if canales['telegram'] else 'no'}] Telegram       "
          f"{'configurado' if canales['telegram'] else 'faltan TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID'}")
    return 0


def _imprimir_top(evaluados, n=10) -> None:
    from .salidas.alertas import titulo_de
    if not evaluados:
        print("No hay anuncios evaluados.")
        return
    print(f"{'Pts':>4}  {'Precio':>8}  {'Ganancia':>9}  Carro")
    for a, ev in evaluados[:n]:
        marca = "  ✕" if _g(ev, "descartado") else ""
        print(f"{_g(ev, 'puntaje', 0):>4}  {_dinero(_g(a, 'precio')):>8}  {_dinero(_g(ev, 'ganancia')):>9}  "
              f"{titulo_de(a)[:60]}{marca}")


def cmd_buscar(args) -> int:
    from .salidas import flujo

    config, secretos = _cargar(args)
    base = flujo.abrir_base(config)
    try:
        print("Buscando en las fuentes disponibles…")
        r = flujo.buscar(config, secretos, base, dry_run=args.dry_run, alertar=not args.sin_alertas,
                         enriquecer=not args.sin_nhtsa)
    finally:
        flujo.cerrar_base(base)
    if r.get("purgados"):
        print(f"Se borraron {r['purgados']} anuncios vencidos (los de eBay duran 6 h según sus términos).")
    print(f"Encontrados: {r['encontrados']} · únicos: {r['unicos']} · evaluados: {len(r['evaluados'])}")
    if not any(not str(v).startswith("no disponible") for v in r["fuentes"].values()):
        print("Ninguna fuente con API está disponible: cargá las claves en .env (ver «fuentes») "
              "o usá el modo manual.")
    _imprimir_top(r["evaluados"])
    mc = str(r["fuentes"].get("marketcheck", ""))
    if r.get("marketcheck") and mc and not mc.startswith("no disponible"):
        print(r["marketcheck"])
    if r["alertas"]:
        print("Alertas:")
        for m in r["alertas"]:
            print(f"  {m}")
    for e in r["errores"]:
        print(f"  ! {e}")
    return 0


def _leer_entrada(ruta: str | None) -> str:
    if ruta and ruta != "-":
        return Path(ruta).read_text(encoding="utf-8-sig", errors="replace")  # -sig: el Bloc de notas agrega BOM
    if sys.stdin is None or sys.stdin.isatty():
        print("Pegá el anuncio y terminá con Ctrl+Z y Enter (Windows) o Ctrl+D (Linux/Mac):", file=sys.stderr)
    datos = sys.stdin.buffer.read() if sys.stdin is not None else b""
    return datos.decode("utf-8-sig", errors="replace")


def cmd_evaluar_texto(args) -> int:
    from .salidas import flujo
    from .salidas.alertas import titulo_de
    from .salidas.panel.servidor import ErrorPedido, validar_manual, validar_opciones_manual

    texto = _leer_entrada(args.archivo)
    try:
        texto, url = validar_manual({"texto": texto, "url": args.url})
        opciones = validar_opciones_manual({"es_subasta": bool(args.subasta), "tipo_subasta": args.subasta,
                                            "puja": args.puja, "comparables": args.comparables,
                                            "valor": args.valor})
    except ErrorPedido as e:
        print(e.mensaje, file=sys.stderr)
        return 2
    config, secretos = _cargar(args)
    base = flujo.abrir_base(config)
    try:
        a, ev = flujo.evaluar_texto(texto, url, config, secretos, base, enriquecer=not args.sin_nhtsa, **opciones)
    finally:
        flujo.cerrar_base(base)
    print(titulo_de(a))
    print(f"Clave: {_g(a, 'clave')}")
    if _g(ev, "descartado"):
        print("DESCARTADO: " + "; ".join(_g(ev, "motivos_descarte") or []))
    print(f"Puntaje: {_g(ev, 'puntaje')}/100 · Precio: {_dinero(_g(a, 'precio'))} · "
          f"Reventa: {_dinero(_g(ev, 'valor_reventa'))} ({_g(ev, 'n_comparables', 0)} comparables) · "
          f"Reparación: {_dinero(_g(ev, 'reparacion_estimada'))}")
    print(f"Ganancia estimada: {_dinero(_g(ev, 'ganancia'))} · Oferta sugerida: {_dinero(_g(ev, 'oferta_sugerida'))}")
    if _g(ev, "explicacion"):
        print()
        print(_g(ev, "explicacion"))
    if _g(ev, "checklist"):
        print("\nQué revisar en persona:")
        for item in _g(ev, "checklist"):
            print(f"  [ ] {item}")
    minimo = int(config.get("comparables_min", 3)) if isinstance(config, dict) else 3
    if (_g(ev, "n_comparables") or 0) < minimo and not _g(ev, "descartado"):
        print(f"\nOjo: con menos de {minimo} comparables el puntaje no pasa de "
              f"{config.get('tope_puntaje_pocos_comparables', 69)} y no hay alerta. Si viste carros parecidos, "
              "cargalos: --comparables \"3500,4200,3900\" (o --valor 4000).")
    print("\nGuardado: aparece en el panel.")
    return 0


def cmd_panel(args) -> int:
    from .salidas.panel import servidor

    config, secretos = _cargar(args)
    ctx = servidor.contexto_real(config, secretos, enriquecer=not args.sin_nhtsa)
    return servidor.correr(ctx, puerto=args.puerto, abrir=not args.no_abrir)


def cmd_registrar(args) -> int:
    from .salidas import filas, flujo
    from .salidas.panel.servidor import ErrorPedido, validar_transaccion

    config, _ = _cargar(args)
    base = flujo.abrir_base(config)
    try:
        if args.lista or not args.tipo:
            trans = [filas.normalizar_transaccion(t) for t in (base.transacciones() or [])]
            estimadas = {f["clave"]: (f.get("evaluacion") or {}).get("ganancia") for f in flujo.filas_de_base(base)}
            if not trans:
                print("Sin compras ni ventas registradas.")
                return 0
            for t in sorted(trans, key=lambda t: t["fecha"]):
                print(f"{t['fecha']}  {t['tipo']:<10} {_dinero(t['monto']):>9}  {t['clave']}  {t['notas']}")
            print()
            for r in filas.resumen_transacciones(trans, estimadas):
                real = "sin vender" if r["ganancia_real"] is None else _dinero(r["ganancia_real"])
                print(f"{r['clave']}: ganancia real {real} · estimada {_dinero(r['ganancia_estimada'])}")
            return 0
        if args.clave is None or args.monto is None:
            print("Uso: registrar TIPO CLAVE MONTO [--fecha AAAA-MM-DD] [--notas TEXTO]", file=sys.stderr)
            return 2
        try:
            t = validar_transaccion({"clave": args.clave, "tipo": args.tipo, "monto": args.monto,
                                     "fecha": args.fecha, "notas": args.notas})
        except ErrorPedido as e:
            print(e.mensaje, file=sys.stderr)
            return 2
        base.registrar_transaccion(t["clave"], t["tipo"], t["monto"], t["fecha"], t["notas"])
        print(f"Registrado: {t['tipo']} de {_dinero(t['monto'])} para {t['clave']} ({t['fecha']}).")
        if t["tipo"] == "venta":
            from .salidas import avisos
            anio = int(t["fecha"][:4])
            aviso = avisos.aviso_ventas(avisos.ventas_del_anio(base, anio), anio)
            if aviso:
                etiqueta = "ATENCIÓN" if aviso["nivel"] == "atencion" else "¡CUIDADO!"
                print(f"\n{etiqueta} {aviso['resumen']}\n{aviso['texto']}\nFuente: {aviso['enlace']}")
        return 0
    finally:
        flujo.cerrar_base(base)


def cmd_demo(args) -> int:
    from .salidas import flujo

    config, _ = _cargar(args)
    base = flujo.abrir_base(config)
    try:
        if args.si_vacia and not flujo.base_vacia(base):
            print("La base ya tiene anuncios: no se carga la demo.")
            return 0
        flujo.cargar_demo(config, base)
    finally:
        flujo.cerrar_base(base)
    return 0


def cmd_limpiar_demo(args) -> int:
    """Borra los anuncios de la fuente \"demo\". Muestra cuántos son y pide confirmación (o --si)."""
    from .salidas import flujo

    config, _ = _cargar(args)
    base = flujo.abrir_base(config)
    try:
        n = flujo.contar_fuente(base, "demo")
        if n == 0:
            print("No hay anuncios de demo en la base.")
            return 0
        print(f"Se van a borrar {n} anuncios ficticios de la demo (con su historial y evaluación).")
        print("Tus compras y ventas registradas no se tocan.")
        if not args.si:
            if sys.stdin is None or not sys.stdin.isatty():
                print("Para confirmar sin preguntar, agregá --si.", file=sys.stderr)
                return 2
            try:
                respuesta = input("¿Borrar? (s/N): ")
            except EOFError:  # en Windows, "< nul" parece una terminal pero no trae respuesta
                respuesta = ""
                print()
            if respuesta.strip().lower() not in ("s", "si", "sí"):
                print("No se borró nada.")
                return 0
        print(f"Listo: se borraron {flujo.limpiar_demo(base)} anuncios de demo.")
        return 0
    finally:
        flujo.cerrar_base(base)


def cmd_abrir(args) -> int:
    """Sin comando (doble clic en el .exe o iniciar.cmd): demo si la base está vacía y abre el panel."""
    args.si_vacia = True
    cmd_demo(args)
    args.puerto, args.no_abrir, args.sin_nhtsa = getattr(args, "puerto", 8766), False, False
    return cmd_panel(args)


# ----------------------------------------------------------------------------- argumentos

def crear_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cazacarros",
                                description="Buscador de carros usados para comprar, arreglar y revender.")
    p.add_argument("--config", default=None, help="ruta de config.toml (por defecto el de la carpeta)")
    sub = p.add_subparsers(dest="comando")

    sub.add_parser("fuentes", help="qué fuentes y alertas están disponibles")

    b = sub.add_parser("buscar", help="buscar, evaluar, guardar y avisar")
    b.add_argument("--dry-run", action="store_true", help="no manda alertas: muestra qué mandaría")
    b.add_argument("--sin-alertas", action="store_true", help="ni siquiera prepara alertas")
    b.add_argument("--sin-nhtsa", action="store_true", help="no consulta VIN ni recalls en NHTSA")

    e = sub.add_parser("evaluar-texto", help="evaluar un anuncio pegado (archivo o entrada estándar)")
    e.add_argument("archivo", nargs="?", help="archivo .txt con el anuncio; sin nada (o -) lee lo que pegues")
    e.add_argument("--url", default=None, help="enlace del anuncio (opcional)")
    e.add_argument("--comparables", default=None,
                   help='precios de carros parecidos que viste, ej. "3500,4200,3900"')
    e.add_argument("--valor", default=None, help="valor de mercado a mano (cuenta como un comparable más)")
    e.add_argument("--subasta", default=None, choices=["copart", "iaa", "gobierno", "otra"],
                   help="es una subasta: cobra sus tarifas")
    e.add_argument("--puja", default=None, help="puja actual de la subasta (pasa a ser el precio)")
    e.add_argument("--sin-nhtsa", action="store_true", help="no consulta VIN ni recalls en NHTSA")

    pa = sub.add_parser("panel", help="abrir el panel web local")
    pa.add_argument("--puerto", type=int, default=8766)
    pa.add_argument("--no-abrir", action="store_true", help="no abrir el navegador")
    pa.add_argument("--sin-nhtsa", action="store_true", help="el modo manual no consulta NHTSA")

    r = sub.add_parser("registrar", help="registrar una compra, reparación, otro gasto o venta real")
    r.add_argument("tipo", nargs="?", choices=["compra", "reparacion", "otro", "venta"],
                   help="otro = impuesto, título, grúa u otro gasto")
    r.add_argument("clave", nargs="?", help="clave del anuncio (fuente:id), la muestra el panel")
    r.add_argument("monto", nargs="?", type=float)
    r.add_argument("--fecha", default=None, help="AAAA-MM-DD (por defecto hoy)")
    r.add_argument("--notas", default="")
    r.add_argument("--lista", action="store_true", help="mostrar lo registrado y la ganancia real")

    d = sub.add_parser("demo", help="cargar anuncios ficticios para ver el panel sin claves")
    d.add_argument("--si-vacia", action="store_true", help="solo si la base no tiene anuncios")

    ld = sub.add_parser("limpiar-demo", help="borrar los anuncios ficticios de la demo")
    ld.add_argument("--si", action="store_true", help="no preguntar (confirmar de una)")
    return p


COMANDOS = {
    "fuentes": cmd_fuentes, "buscar": cmd_buscar, "evaluar-texto": cmd_evaluar_texto, "panel": cmd_panel,
    "registrar": cmd_registrar, "demo": cmd_demo, "limpiar-demo": cmd_limpiar_demo, None: cmd_abrir,
}


def main(argv=None) -> int:
    for flujo_salida in (sys.stdout, sys.stderr):
        try:
            flujo_salida.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    args = crear_parser().parse_args(argv)
    try:
        return COMANDOS[args.comando](args) or 0
    except KeyboardInterrupt:
        return 130
    except ValueError as e:
        from .config import ErrorConfig
        if not isinstance(e, ErrorConfig):
            raise
        print(f"No se pudo leer la configuración: {e}", file=sys.stderr)
        if _carpeta_exe() is not None and args.comando is None:
            # doble clic en el .exe: que la ventana no se cierre antes de leer el error
            try:
                input("Apretá Enter para cerrar.")
            except EOFError:
                pass
        return 1
    except ModuleNotFoundError as e:
        print(f"Falta una pieza de cazacarros ({e.name}). ¿Está completa la carpeta?", file=sys.stderr)
        return 1
