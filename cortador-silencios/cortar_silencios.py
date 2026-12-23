"""Cortador de silencios: saca las pausas de un video o audio.

Uso rápido:
    python cortar_silencios.py mi_video.mp4
    python cortar_silencios.py mi_video.mp4 --solo-analizar
    python cortar_silencios.py clase.mp3 --umbral -35 --min-silencio 0.8

El archivo original NUNCA se modifica: se crea uno nuevo con "_sin_silencios"
en el nombre. Si ese archivo ya existe, primero pregunta antes de pisarlo.
"""

import argparse
import sys
from pathlib import Path

from cortador.motor import ErrorCortador, detectar_silencios_texto, exportar, info_archivo
from cortador.nucleo import calcular_tramos, duracion_total, formatear_tiempo, leer_silencios


def preparar_argumentos(argv=None):
    p = argparse.ArgumentParser(
        prog="cortar_silencios",
        description="Saca las pausas de un video o audio y guarda una copia nueva.",
    )
    p.add_argument("entrada", help="video o audio a procesar (mp4, mov, mkv, mp3, wav, m4a...)")
    p.add_argument("-o", "--salida", help="archivo de salida (por defecto: <nombre>_sin_silencios.<ext>)")
    p.add_argument("--umbral", type=float, default=-30,
                   help="volumen en dB por debajo del cual se considera silencio (defecto -30; "
                        "más negativo = corta menos)")
    p.add_argument("--min-silencio", type=float, default=0.5,
                   help="segundos mínimos de pausa para cortarla (defecto 0.5)")
    p.add_argument("--margen", type=float, default=0.15,
                   help="segundos de pausa que se dejan antes y después de cada frase (defecto 0.15)")
    p.add_argument("--solo-analizar", action="store_true",
                   help="solo muestra qué cortaría, sin crear ningún archivo")
    p.add_argument("--si", action="store_true",
                   help="no preguntar: pisar la salida si ya existe")
    return p.parse_args(argv)


def ruta_salida(entrada, salida=None):
    if salida:
        return Path(salida)
    return entrada.with_name(f"{entrada.stem}_sin_silencios{entrada.suffix}")


def confirmar(pregunta, entrada_func=input):
    respuesta = entrada_func(f"{pregunta} [s/N]: ").strip().lower()
    return respuesta in ("s", "si", "sí", "y", "yes")


def main(argv=None, entrada_func=input):
    args = preparar_argumentos(argv)
    entrada = Path(args.entrada)
    if not entrada.is_file():
        print(f"No existe el archivo: {entrada}")
        return 2
    salida = ruta_salida(entrada, args.salida)
    if salida.resolve() == entrada.resolve():
        print("La salida no puede ser el mismo archivo de entrada.")
        return 2

    try:
        duracion, tiene_video, tiene_audio = info_archivo(entrada)
        if not tiene_audio:
            print("El archivo no tiene audio: no hay silencios para detectar.")
            return 2
        print(f"Analizando {entrada.name} ({formatear_tiempo(duracion)})...")
        texto = detectar_silencios_texto(entrada, args.umbral, args.min_silencio)
        silencios = leer_silencios(texto, duracion)
        tramos = calcular_tramos(silencios, duracion, margen=args.margen)
    except ErrorCortador as e:
        print(f"Error: {e}")
        return 1

    final = duracion_total(tramos)
    print(f"Pausas encontradas: {len(silencios)}")
    for ini, fin in silencios[:20]:
        print(f"  - {formatear_tiempo(ini)} a {formatear_tiempo(fin)} ({fin - ini:.2f} s)")
    if len(silencios) > 20:
        print(f"  ... y {len(silencios) - 20} más")
    print(f"Duración: {formatear_tiempo(duracion)} -> {formatear_tiempo(final)} "
          f"(se ahorran {duracion - final:.1f} s)")

    if args.solo_analizar:
        print("Modo análisis: no se creó ningún archivo.")
        return 0
    if not silencios:
        print("No hay pausas para cortar con esta configuración. No se creó nada.")
        return 0
    if not tramos:
        print("Todo el archivo parece silencio. Probá con un --umbral más negativo (ej. -40).")
        return 1

    if salida.exists() and not args.si:
        print(f"Atención: ya existe {salida}")
        if not confirmar("¿Lo reemplazo por la versión nueva?", entrada_func):
            print("Cancelado. No se tocó nada.")
            return 0

    print(f"Exportando a {salida} ...")
    try:
        exportar(entrada, salida, tramos, tiene_video)
    except ErrorCortador as e:
        print(f"Error: {e}")
        return 1
    print(f"Listo: {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
