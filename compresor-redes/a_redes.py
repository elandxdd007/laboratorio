"""Compresor para redes: achica un video para WhatsApp, Discord o Instagram.

Uso rápido:
    python a_redes.py mi_video.mp4                      (perfil WhatsApp)
    python a_redes.py mi_video.mp4 --para discord
    python a_redes.py mi_video.mp4 --para instagram
    python a_redes.py mi_video.mp4 --mb 8               (tamaño a medida)
    python a_redes.py mi_video.mp4 --solo-analizar

El archivo original NUNCA se modifica: se crea uno nuevo con "_whatsapp" (o el perfil) en el nombre.
Si ese archivo ya existe, primero pregunta antes de reemplazarlo.
"""

import argparse
import sys
from pathlib import Path

from compresor.motor import comprimir, info_video
from compresor.nucleo import (BYTES_POR_MB, PERFILES, ErrorCompresor, formatear_mb,
                              formatear_tiempo, perfil, planificar, ya_cumple)

EXTENSIONES_SALIDA = (".mp4", ".m4v", ".mov")


def preparar_argumentos(argv=None):
    p = argparse.ArgumentParser(
        prog="a_redes",
        description="Achica un video para mandarlo por WhatsApp, Discord o subirlo a Instagram.",
    )
    p.add_argument("entrada", help="video a comprimir (mp4, mov, mkv...)")
    p.add_argument("--para", choices=list(PERFILES), default="whatsapp",
                   help="red de destino: whatsapp (defecto), discord o instagram")
    p.add_argument("--mb", type=float,
                   help="tamaño máximo en MB (reemplaza el del perfil; ej.: --mb 10)")
    p.add_argument("-o", "--salida", help="archivo de salida (por defecto: <nombre>_<red>.mp4)")
    p.add_argument("--rapido", action="store_true",
                   help="comprime más rápido, con un poco menos de calidad")
    p.add_argument("--solo-analizar", action="store_true",
                   help="solo muestra qué haría, sin crear ningún archivo")
    p.add_argument("--forzar", action="store_true",
                   help="comprimir aunque el video ya sirva tal cual")
    p.add_argument("--si", action="store_true",
                   help="no preguntar: reemplazar la salida si ya existe")
    return p.parse_args(argv)


def ruta_salida(entrada, para, mb=None, salida=None):
    if salida:
        return Path(salida)
    sufijo = f"{mb:g}mb" if mb is not None else para
    return entrada.with_name(f"{entrada.stem}_{sufijo}.mp4")


def confirmar(pregunta, entrada_func=input):
    respuesta = entrada_func(f"{pregunta} [s/N]: ").strip().lower()
    return respuesta in ("s", "si", "sí", "y", "yes")


def describir_original(entrada, info):
    audio = "con audio" if info["tiene_audio"] else "sin audio"
    fps = f", {info['fps']:.0f} fps" if info.get("fps") else ""
    return (f"Original: {entrada.name} - {info['ancho']}x{info['alto']}{fps}, "
            f"{formatear_tiempo(info['duracion'])}, {formatear_mb(info['tamano_bytes'])}, "
            f"{info['codec']}, {audio}")


def describir_plan(plan):
    fps = f", {plan['fps']} fps" if plan["fps"] else ""
    audio = f" + audio {plan['audio_kbps']} kb/s" if plan["audio_kbps"] else " (sin audio)"
    return (f"Plan: {plan['ancho']}x{plan['alto']}{fps}, video {plan['video_kbps']} kb/s{audio}. "
            f"Peso estimado: ~{plan['estimado_mb']:.1f} MB.")


def main(argv=None, entrada_func=input):
    args = preparar_argumentos(argv)
    entrada = Path(args.entrada)
    if not entrada.is_file():
        print(f"No existe el archivo: {entrada}")
        return 2
    salida = ruta_salida(entrada, args.para, args.mb, args.salida)
    if salida.suffix.lower() not in EXTENSIONES_SALIDA:
        print(f"La salida tiene que ser {', '.join(EXTENSIONES_SALIDA)}.")
        return 2
    if salida.resolve() == entrada.resolve():
        print("La salida no puede ser el mismo archivo de entrada.")
        return 2

    try:
        p = perfil(args.para, args.mb)
        info = info_video(entrada)
    except ErrorCompresor as e:
        print(f"Error: {e}")
        return 1

    print(describir_original(entrada, info))
    limite = f"hasta {p['max_mb']:g} MB, " if p["max_mb"] is not None else ""
    print(f"Destino: {args.para} ({limite}lado corto máx. {p['max_corto']} px, máx. {p['max_fps']} fps)")

    if ya_cumple(info, p) and not args.forzar:
        print("Este video ya sirve tal cual para ese destino: no hace falta comprimirlo. No se creó nada.")
        print("(Si igual querés achicarlo, usá --forzar o pedile menos MB con --mb.)")
        return 0

    try:
        plan = planificar(info, p)
    except ErrorCompresor as e:
        print(f"Error: {e}")
        return 1
    print(describir_plan(plan))

    if args.solo_analizar:
        print("Modo análisis: no se creó ningún archivo.")
        return 0

    if salida.exists() and not args.si:
        print(f"Atención: ya existe {salida}")
        if not confirmar("¿Lo reemplazo por la versión nueva?", entrada_func):
            print("Cancelado. No se tocó nada.")
            return 0

    preset = "veryfast" if args.rapido else "medium"
    print(f"Comprimiendo a {salida} (dos pasadas) ...")
    try:
        tamano = comprimir(entrada, salida, plan, preset)
        limite_bytes = p["max_mb"] * BYTES_POR_MB if p["max_mb"] is not None else None
        if limite_bytes and tamano > limite_bytes:
            # Pasa poco seguido (videos muy cortos o muy movidos): un segundo intento más ajustado.
            plan["video_kbps"] = int(plan["video_kbps"] * limite_bytes * 0.95 / tamano)
            print(f"Salió {formatear_mb(tamano)}, se pasa del límite. Reintento con "
                  f"{plan['video_kbps']} kb/s ...")
            tamano = comprimir(entrada, salida, plan, preset)
    except ErrorCompresor as e:
        print(f"Error: {e}")
        return 1

    ahorro = 100 * (1 - tamano / info["tamano_bytes"]) if info["tamano_bytes"] else 0
    print(f"Listo: {salida} - {formatear_mb(tamano)} (antes {formatear_mb(info['tamano_bytes'])}, "
          f"{ahorro:.0f}% menos)")
    if limite_bytes and tamano > limite_bytes:
        print(f"Ojo: todavía pesa más de {p['max_mb']:g} MB. Probá con --mb más chico.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
