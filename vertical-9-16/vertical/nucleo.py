"""Lógica pura (sin FFmpeg): medidas, encuadre y armado del filtro.

Todo lo de acá se puede probar sin tener FFmpeg instalado.
"""

import math

MODOS = ("desenfocado", "negro", "recorte")

# Atajos para --tamano
ATAJOS = {"1080": (1080, 1920), "720": (720, 1280), "540": (540, 960)}

DESCRIPCION_MODOS = {
    "desenfocado": "el video entero al centro y, de fondo, el mismo video ampliado y desenfocado",
    "negro": "el video entero al centro con franjas negras arriba y abajo",
    "recorte": "se recorta el centro del video para llenar toda la pantalla (se pierden los costados)",
}


class ErrorVertical(Exception):
    """Error con un mensaje claro para mostrarle al usuario."""


def _par_hacia_abajo(n):
    return max(2, int(n) // 2 * 2)


def _par_hacia_arriba(valor):
    n = math.ceil(valor - 1e-6)  # tolera errores de redondeo (1920.0000001 -> 1920)
    return n + 1 if n % 2 else n


def leer_tamano(texto):
    """Convierte "1080x1920" (o un atajo: 1080, 720, 540) en (ancho, alto)."""
    t = str(texto).strip().lower().replace("×", "x")
    if t in ATAJOS:
        return ATAJOS[t]
    partes = t.split("x")
    if len(partes) != 2:
        raise ErrorVertical(f"Tamaño no válido: {texto!r}. Usá por ejemplo 1080x1920 o 720.")
    try:
        ancho, alto = int(partes[0]), int(partes[1])
    except ValueError:
        raise ErrorVertical(f"Tamaño no válido: {texto!r}. Usá por ejemplo 1080x1920 o 720.") from None
    if ancho <= 0 or alto <= 0:
        raise ErrorVertical("El ancho y el alto tienen que ser mayores que cero.")
    if ancho % 2 or alto % 2:
        raise ErrorVertical("El ancho y el alto tienen que ser números pares (lo pide H.264).")
    if ancho >= alto:
        raise ErrorVertical("Para un video vertical el alto tiene que ser mayor que el ancho (ej. 1080x1920).")
    return ancho, alto


def medidas_visibles(stream):
    """Ancho y alto con que se VE el video (tiene en cuenta píxeles no cuadrados y rotación).

    `stream` es el diccionario de un stream de video tal como lo devuelve ffprobe en JSON.
    """
    ancho = int(stream.get("width") or 0)
    alto = int(stream.get("height") or 0)
    if ancho <= 0 or alto <= 0:
        raise ErrorVertical("No pude leer el tamaño del video.")

    sar = str(stream.get("sample_aspect_ratio") or "1:1")
    try:
        num, den = (int(x) for x in sar.split(":"))
    except ValueError:
        num = den = 1
    if num > 0 and den > 0 and num != den:
        ancho = round(ancho * num / den)

    # Los videos de celular suelen venir "acostados" con una marca de rotación.
    rotacion = 0
    tags = stream.get("tags") or {}
    if "rotate" in tags:
        try:
            rotacion = int(float(tags["rotate"]))
        except ValueError:
            rotacion = 0
    for dato in stream.get("side_data_list") or []:
        if "rotation" in dato:
            try:
                rotacion = int(float(dato["rotation"]))
            except (TypeError, ValueError):
                pass
    if abs(rotacion) % 180 == 90:
        ancho, alto = alto, ancho
    return ancho, alto


def es_vertical(ancho, alto, tolerancia=0.02):
    """True si el video ya es 9:16 (o más angosto todavía)."""
    return ancho / alto <= 9 / 16 + tolerancia


def encuadre(ancho, alto, ancho_sal, alto_sal):
    """Dónde queda el video entero dentro del cuadro vertical.

    Devuelve (w, h, x, y): tamaño del video achicado y su posición, todo en números pares.
    """
    escala = min(ancho_sal / ancho, alto_sal / alto)
    w = min(ancho_sal, _par_hacia_abajo(ancho * escala))
    h = min(alto_sal, _par_hacia_abajo(alto * escala))
    x = _par_hacia_abajo((ancho_sal - w) / 2) if ancho_sal > w else 0
    y = _par_hacia_abajo((alto_sal - h) / 2) if alto_sal > h else 0
    return w, h, x, y


def cubrir(ancho, alto, ancho_sal, alto_sal):
    """Tamaño al que hay que agrandar el video para que tape todo el cuadro (después se recorta)."""
    escala = max(ancho_sal / ancho, alto_sal / alto)
    w = max(ancho_sal, _par_hacia_arriba(ancho * escala))
    h = max(alto_sal, _par_hacia_arriba(alto * escala))
    return w, h


def construir_filtro(modo, ancho, alto, ancho_sal, alto_sal, desenfoque=20, oscurecer=0.10):
    """Arma el filtro de FFmpeg (-filter_complex). La salida del filtro se llama [v]."""
    if modo not in MODOS:
        raise ErrorVertical(f"Modo desconocido: {modo!r}. Opciones: {', '.join(MODOS)}.")
    if not 1 <= desenfoque <= 100:
        raise ErrorVertical("--desenfoque tiene que estar entre 1 y 100.")
    if not 0 <= oscurecer <= 0.5:
        raise ErrorVertical("--oscurecer tiene que estar entre 0 y 0.5.")

    if modo == "recorte":
        cw, ch = cubrir(ancho, alto, ancho_sal, alto_sal)
        return f"[0:v]scale={cw}:{ch},setsar=1,crop={ancho_sal}:{alto_sal},format=yuv420p[v]"

    w, h, x, y = encuadre(ancho, alto, ancho_sal, alto_sal)
    if modo == "negro":
        return (f"[0:v]scale={w}:{h},setsar=1,"
                f"pad={ancho_sal}:{alto_sal}:{x}:{y}:black,format=yuv420p[v]")

    cw, ch = cubrir(ancho, alto, ancho_sal, alto_sal)
    return (
        "[0:v]split=2[fondo][frente];"
        f"[fondo]scale={cw}:{ch},setsar=1,crop={ancho_sal}:{alto_sal},"
        f"gblur=sigma={desenfoque:g},eq=brightness={-oscurecer:.2f}[fondo2];"
        f"[frente]scale={w}:{h},setsar=1[frente2];"
        f"[fondo2][frente2]overlay={x}:{y},format=yuv420p[v]"
    )


def formatear_tiempo(segundos):
    """75.5 -> '1:15'."""
    segundos = max(0, int(round(segundos)))
    h, resto = divmod(segundos, 3600)
    m, s = divmod(resto, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
