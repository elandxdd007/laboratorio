"""Lógica pura del cortador de silencios (sin FFmpeg, fácil de probar).

Flujo:
1. FFmpeg (filtro silencedetect) lista los silencios del audio.
2. leer_silencios() convierte ese texto en una lista de (inicio, fin).
3. calcular_tramos() arma los pedazos que se QUEDAN, dejando un margen
   antes y después de cada silencio para que los cortes no queden bruscos.
4. construir_filtro() arma el filtro de FFmpeg que pega esos pedazos.
"""

import re

_RE_INICIO = re.compile(r"silence_start:\s*(-?[0-9.]+)")
_RE_FIN = re.compile(r"silence_end:\s*(-?[0-9.]+)")


def leer_silencios(texto_ffmpeg, duracion):
    """Lee la salida de silencedetect y devuelve [(inicio, fin), ...].

    Si el archivo termina en silencio y FFmpeg no informa el final,
    se usa la duración total como fin.
    """
    silencios = []
    inicio = None
    for linea in texto_ffmpeg.splitlines():
        m = _RE_INICIO.search(linea)
        if m:
            inicio = max(0.0, float(m.group(1)))
            continue
        m = _RE_FIN.search(linea)
        if m and inicio is not None:
            fin = min(float(m.group(1)), duracion)
            if fin > inicio:
                silencios.append((inicio, fin))
            inicio = None
    if inicio is not None and duracion > inicio:
        silencios.append((inicio, duracion))
    return silencios


def calcular_tramos(silencios, duracion, margen=0.15, tramo_minimo=0.2):
    """Devuelve los tramos que se conservan: [(inicio, fin), ...].

    margen: segundos de silencio que se dejan pegados a cada parte con voz.
    tramo_minimo: tramos con voz más cortos que esto se descartan (ruiditos).
    """
    if duracion <= 0:
        return []
    # Cada silencio se achica por el margen en los dos lados.
    cortes = []
    for ini, fin in sorted(silencios):
        a = ini + margen if ini > 0 else 0.0
        b = fin - margen if fin < duracion else duracion
        if b > a:
            cortes.append((a, b))

    tramos = []
    cursor = 0.0
    for a, b in cortes:
        if a > cursor:
            tramos.append((cursor, a))
        cursor = max(cursor, b)
    if cursor < duracion:
        tramos.append((cursor, duracion))

    return [(round(a, 3), round(b, 3)) for a, b in tramos if b - a >= tramo_minimo]


def duracion_total(tramos):
    """Suma la duración de una lista de tramos."""
    return round(sum(b - a for a, b in tramos), 3)


def construir_filtro(tramos, tiene_video=True, tiene_audio=True):
    """Arma el filtro de FFmpeg que deja solo los tramos indicados.

    Usa select/aselect con between(t,inicio,fin) y rehace las marcas de
    tiempo para que no queden huecos.
    """
    if not tramos:
        raise ValueError("No queda nada para conservar: todo el archivo es silencio.")
    condicion = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in tramos)
    partes = []
    if tiene_video:
        partes.append(f"[0:v]select='{condicion}',setpts=N/FRAME_RATE/TB[v]")
    if tiene_audio:
        partes.append(f"[0:a]aselect='{condicion}',asetpts=N/SR/TB[a]")
    return ";".join(partes)


def formatear_tiempo(segundos):
    """3725.5 -> '1:02:05.5' ; 65.25 -> '1:05.25'."""
    segundos = max(0.0, segundos)
    h = int(segundos // 3600)
    m = int((segundos % 3600) // 60)
    s = segundos - h * 3600 - m * 60
    texto_s = f"{s:05.2f}".rstrip("0").rstrip(".")
    if "." not in texto_s and len(texto_s) < 2:
        texto_s = texto_s.zfill(2)
    elif "." in texto_s and texto_s.index(".") < 2:
        texto_s = "0" + texto_s
    return f"{h}:{m:02d}:{texto_s}" if h else f"{m}:{texto_s}"
