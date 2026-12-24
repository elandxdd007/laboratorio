"""Vertical 9:16: pasa un video horizontal a vertical para Shorts, Reels o TikTok.

Uso rápido:
    python a_vertical.py mi_video.mp4
    python a_vertical.py mi_video.mp4 --solo-analizar
    python a_vertical.py mi_video.mp4 --modo negro --tamano 720

El archivo original NUNCA se modifica: se crea uno nuevo con "_vertical" en el nombre.
Si ese archivo ya existe, primero pregunta antes de pisarlo.
"""

import argparse
import sys
from pathlib import Path

from vertical.motor import exportar, info_video
from vertical.nucleo import (DESCRIPCION_MODOS, MODOS, ErrorVertical, construir_filtro,
                             cubrir, encuadre, es_vertical, formatear_tiempo, leer_tamano)

EXTENSIONES_SALIDA = (".mp4", ".mov", ".m4v", ".mkv")


def preparar_argumentos(argv=None):
    p = argparse.ArgumentParser(
        prog="a_vertical",
        description="Pasa un video horizontal a vertical 9:16 y guarda una copia nueva.",
    )
    p.add_argument("entrada", help="video a convertir (mp4, mov, mkv...)")
    p.add_argument("-o", "--salida", help="archivo de salida (por defecto: <nombre>_vertical.mp4)")
    p.add_argument("--modo", choices=MODOS, default="desenfocado",
                   help="desenfocado (defecto): fondo con el mismo video desenfocado; "
                        "negro: franjas negras; recorte: llena la pantalla cortando los costados")
    p.add_argument("--tamano", default="1080x1920",
                   help="tamaño de salida: 1080x1920 (defecto), 720x1280, o los atajos 1080 / 720 / 540")
    p.add_argument("--desenfoque", type=float, default=20,
                   help="cuánto se desenfoca el fondo, de 1 a 100 (defecto 20)")
    p.add_argument("--oscurecer", type=float, default=0.10,
                   help="cuánto se oscurece el fondo, de 0 a 0.5 (defecto 0.10)")
    p.add_argument("--solo-analizar", action="store_true",
                   help="solo muestra qué haría, sin crear ningún archivo")
    p.add_argument("--forzar", action="store_true",
                   help="convertir aunque el video ya sea vertical")
    p.add_argument("--si", action="store_true",
                   help="no preguntar: pisar la salida si ya existe")
    return p.parse_args(argv)


def ruta_salida(entrada, salida=None):
    if salida:
        return Path(salida)
    return entrada.with_name(f"{entrada.stem}_vertical.mp4")


def confirmar(pregunta, entrada_func=input):
    respuesta = entrada_func(f"{pregunta} [s/N]: ").strip().lower()
    return respuesta in ("s", "si", "sí", "y", "yes")


def describir_plan(modo, ancho, alto, ancho_sal, alto_sal):
    lineas = [f"Salida: {ancho_sal}x{alto_sal}, modo {modo}: {DESCRIPCION_MODOS[modo]}."]
    if modo == "recorte":
        cw, _ = cubrir(ancho, alto, ancho_sal, alto_sal)
        perdido = 100 * (1 - ancho_sal / cw) if cw > ancho_sal else 0
        lineas.append(f"Se ve el centro del video; se pierde ~{perdido:.0f}% del ancho original.")
    else:
        w, h, x, y = encuadre(ancho, alto, ancho_sal, alto_sal)
        lineas.append(f"El video entero queda en {w}x{h}, centrado (franjas de {y} px arriba y abajo).")
    return lineas


def main(argv=None, entrada_func=input):
    args = preparar_argumentos(argv)
    entrada = Path(args.entrada)
    if not entrada.is_file():
        print(f"No existe el archivo: {entrada}")
        return 2
    salida = ruta_salida(entrada, args.salida)
    if salida.suffix.lower() not in EXTENSIONES_SALIDA:
        print(f"La salida tiene que ser un video ({', '.join(EXTENSIONES_SALIDA)}).")
        return 2
    if salida.resolve() == entrada.resolve():
        print("La salida no puede ser el mismo archivo de entrada.")
        return 2

    try:
        ancho_sal, alto_sal = leer_tamano(args.tamano)
        info = info_video(entrada)
        ancho, alto = info["ancho"], info["alto"]
        filtro = construir_filtro(args.modo, ancho, alto, ancho_sal, alto_sal,
                                  args.desenfoque, args.oscurecer)
    except ErrorVertical as e:
        print(f"Error: {e}")
        return 1

    forma = "vertical" if alto > ancho else ("cuadrado" if alto == ancho else "horizontal")
    audio = "con audio" if info["tiene_audio"] else "sin audio"
    print(f"Original: {entrada.name} - {ancho}x{alto} ({forma}), "
          f"{formatear_tiempo(info['duracion'])}, {audio}")

    if es_vertical(ancho, alto) and not args.forzar:
        print("Este video ya es vertical 9:16: no hace falta convertirlo. No se creó nada.")
        print("(Si igual querés cambiarle el tamaño, usá --forzar.)")
        return 0

    for linea in describir_plan(args.modo, ancho, alto, ancho_sal, alto_sal):
        print(linea)

    if args.solo_analizar:
        print("Modo análisis: no se creó ningún archivo.")
        return 0

    if salida.exists() and not args.si:
        print(f"Atención: ya existe {salida}")
        if not confirmar("¿Lo reemplazo por la versión nueva?", entrada_func):
            print("Cancelado. No se tocó nada.")
            return 0

    print(f"Exportando a {salida} ...")
    try:
        exportar(entrada, salida, filtro, info["tiene_audio"])
    except ErrorVertical as e:
        print(f"Error: {e}")
        return 1
    print(f"Listo: {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
