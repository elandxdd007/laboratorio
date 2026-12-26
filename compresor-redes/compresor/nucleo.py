"""Lógica pura del compresor (sin FFmpeg): perfiles, cálculo de bitrate y tamaño de salida.

Todo lo de acá se puede probar sin videos.
"""

from fractions import Fraction


class ErrorCompresor(Exception):
    """Error con un mensaje en español listo para mostrarle al usuario."""


# MB "de los de la red": 1 MB = 1.000.000 bytes (el número más chico, para ir a lo seguro).
BYTES_POR_MB = 1_000_000

# Parte del límite que se usa de verdad: el resto queda de margen por el contenedor MP4
# y porque el bitrate nunca sale exacto.
MARGEN = 0.94

# Perfiles. max_mb=None significa "sin límite de tamaño que importe" (se usa el techo de calidad).
PERFILES = {
    "whatsapp": {
        "max_mb": 64,
        "max_corto": 720,
        "max_fps": 30,
        "descripcion": "WhatsApp: hasta 64 MB y 720p (el límite de WhatsApp con conexión lenta).",
    },
    "discord": {
        "max_mb": 20,
        "max_corto": 1080,
        "max_fps": 30,
        "descripcion": "Discord sin Nitro: hasta 20 MB por archivo.",
    },
    "instagram": {
        "max_mb": None,
        "max_corto": 1080,
        "max_fps": 60,
        "descripcion": "Instagram (Reels/feed): MP4 H.264 + AAC, hasta 1080p, sin pasarse de bitrate.",
    },
}

# Bitrate de video "suficiente" según la resolución (lado corto). Por encima de esto
# no se gana calidad que se note en una red social, solo peso.
TECHO_KBPS = {1080: 5000, 720: 2500, 480: 1200, 360: 700, 240: 400}

# Con poco bitrate se ve mejor un video más chico que uno grande lleno de cuadraditos.
# (bitrate mínimo de video en kbps, lado corto máximo)
ESCALERA = [(2500, 1080), (1000, 720), (500, 480), (250, 360), (0, 240)]

# Por debajo de esto ya no vale la pena: se ve muy mal.
MIN_VIDEO_KBPS = 100


def perfil(nombre, mb=None):
    """Devuelve una copia del perfil. Con mb se reemplaza el límite de tamaño."""
    if nombre not in PERFILES:
        raise ErrorCompresor(f"Perfil desconocido: {nombre}. Opciones: {', '.join(PERFILES)}")
    p = dict(PERFILES[nombre])
    if mb is not None:
        if mb <= 0:
            raise ErrorCompresor("El tamaño en MB tiene que ser mayor que 0.")
        p["max_mb"] = float(mb)
    return p


def leer_fps(texto):
    """'30000/1001' -> 29.97. Devuelve 0.0 si no se puede leer."""
    try:
        valor = Fraction(str(texto))
    except (ValueError, ZeroDivisionError):
        return 0.0
    return float(valor) if valor > 0 else 0.0


def medidas_visibles(stream):
    """Ancho y alto tal como se ven (respeta la rotación del celular y los píxeles no cuadrados)."""
    ancho = int(stream.get("width") or 0)
    alto = int(stream.get("height") or 0)
    if not ancho or not alto:
        raise ErrorCompresor("No pude leer el tamaño del video.")
    sar = stream.get("sample_aspect_ratio") or "1:1"
    try:
        num, den = (int(x) for x in sar.split(":"))
        if num > 0 and den > 0 and num != den:
            ancho = round(ancho * num / den)
    except ValueError:
        pass
    rotacion = 0
    for dato in stream.get("side_data_list", []) or []:
        if "rotation" in dato:
            rotacion = int(float(dato["rotation"]))
    if not rotacion:
        rotacion = int(float((stream.get("tags") or {}).get("rotate", 0) or 0))
    if abs(rotacion) % 180 == 90:
        ancho, alto = alto, ancho
    return ancho, alto


def par(n):
    """Redondea a número par (H.264 con yuv420p lo pide), mínimo 2."""
    return max(2, int(round(n / 2)) * 2)


def escalar(ancho, alto, max_corto):
    """Achica para que el lado corto no pase de max_corto. Nunca agranda."""
    corto = min(ancho, alto)
    if corto <= max_corto:
        return par(ancho), par(alto)
    factor = max_corto / corto
    return par(ancho * factor), par(alto * factor)


def lado_corto_para(kbps_video):
    for minimo, corto in ESCALERA:
        if kbps_video >= minimo:
            return corto
    return ESCALERA[-1][1]


def techo_para(lado_corto):
    """Techo de bitrate para un lado corto (usa el escalón más cercano por arriba)."""
    for corto in sorted(TECHO_KBPS):
        if lado_corto <= corto:
            return TECHO_KBPS[corto]
    return TECHO_KBPS[max(TECHO_KBPS)]


def kbps_para_tamano(mb, duracion):
    """Bitrate total (kbps) para que un video de 'duracion' segundos pese 'mb' (con margen)."""
    if duracion <= 0:
        raise ErrorCompresor("No pude leer la duración del video.")
    bits = mb * BYTES_POR_MB * 8 * MARGEN
    return bits / duracion / 1000


def planificar(info, p):
    """Arma el plan de compresión. info: ancho, alto, duracion, fps, tiene_audio, tamano_bytes.

    Devuelve un dict con: ancho, alto, fps (o None si no cambia), video_kbps, audio_kbps,
    estimado_mb.
    """
    duracion = info["duracion"]
    audio_kbps = 128 if info["tiene_audio"] else 0
    techo_perfil = techo_para(p["max_corto"])

    if p["max_mb"] is not None:
        total = kbps_para_tamano(p["max_mb"], duracion)
        if info["tiene_audio"] and total < 700:
            audio_kbps = 64  # con poco lugar, el audio cede primero
        video_kbps = total - audio_kbps
        if video_kbps < MIN_VIDEO_KBPS:
            minimo_mb = (MIN_VIDEO_KBPS + audio_kbps) * 1000 * duracion / 8 / BYTES_POR_MB / MARGEN
            raise ErrorCompresor(
                f"El video dura {formatear_tiempo(duracion)}: no entra en {p['max_mb']:g} MB sin "
                f"verse muy mal. Necesitaría al menos {minimo_mb:.0f} MB, o recortarlo."
            )
    else:
        video_kbps = techo_perfil

    max_corto = min(p["max_corto"], lado_corto_para(video_kbps))
    ancho, alto = escalar(info["ancho"], info["alto"], max_corto)
    video_kbps = min(video_kbps, techo_para(min(ancho, alto)))

    # No tiene sentido darle más bitrate que el que ya tenía el original.
    if info.get("video_kbps"):
        video_kbps = min(video_kbps, info["video_kbps"])

    fps = None
    if info.get("fps") and info["fps"] > p["max_fps"] + 0.5:
        fps = p["max_fps"]

    estimado = (video_kbps + audio_kbps) * 1000 * duracion / 8 / BYTES_POR_MB
    return {
        "ancho": ancho,
        "alto": alto,
        "fps": fps,
        "video_kbps": int(video_kbps),
        "audio_kbps": audio_kbps,
        "estimado_mb": estimado,
    }


def ya_cumple(info, p):
    """True si el original ya sirve tal cual para el perfil (no hace falta comprimir)."""
    if info.get("codec") != "h264":
        return False
    if info["tiene_audio"] and info.get("codec_audio") not in ("aac", None):
        return False
    if min(info["ancho"], info["alto"]) > p["max_corto"]:
        return False
    if info.get("fps") and info["fps"] > p["max_fps"] + 0.5:
        return False
    if p["max_mb"] is not None and info["tamano_bytes"] > p["max_mb"] * BYTES_POR_MB:
        return False
    if p["max_mb"] is None and info.get("video_kbps", 0) > techo_para(min(info["ancho"], info["alto"])) * 1.5:
        return False
    return True


def formatear_tiempo(segundos):
    s = int(round(segundos))
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def formatear_mb(bytes_):
    return f"{bytes_ / BYTES_POR_MB:.1f} MB"
