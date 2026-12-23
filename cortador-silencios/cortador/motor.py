"""Todo lo que habla con FFmpeg: buscarlo, analizar el archivo y exportar."""

import json
import os
import shutil
import subprocess
from pathlib import Path

from .nucleo import construir_filtro

# Carpeta "herramientas" del Laboratorio (dos niveles arriba de este archivo).
_HERRAMIENTAS = Path(__file__).resolve().parents[2] / "herramientas"


class ErrorCortador(Exception):
    """Error con un mensaje claro para mostrarle al usuario."""


def buscar_programa(nombre):
    """Busca ffmpeg/ffprobe: variable FFMPEG_DIR, el PATH o laboratorio/herramientas."""
    exe = nombre + (".exe" if os.name == "nt" else "")
    carpeta_env = os.environ.get("FFMPEG_DIR")
    if carpeta_env and (Path(carpeta_env) / exe).is_file():
        return str(Path(carpeta_env) / exe)
    en_path = shutil.which(nombre)
    if en_path:
        return en_path
    if _HERRAMIENTAS.is_dir():
        for candidato in sorted(_HERRAMIENTAS.rglob(exe)):
            return str(candidato)
    raise ErrorCortador(
        f"No encontré {nombre}. Instalá FFmpeg (ver README) o poné la carpeta "
        f"de los .exe en la variable FFMPEG_DIR."
    )


def _correr(cmd):
    return subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )


def info_archivo(ruta):
    """Devuelve (duracion, tiene_video, tiene_audio) usando ffprobe."""
    cmd = [buscar_programa("ffprobe"), "-v", "error", "-show_format",
           "-show_streams", "-of", "json", str(ruta)]
    r = _correr(cmd)
    if r.returncode != 0:
        raise ErrorCortador(f"FFmpeg no pudo leer el archivo: {r.stderr.strip()}")
    datos = json.loads(r.stdout or "{}")
    tipos = {s.get("codec_type") for s in datos.get("streams", [])}
    # Una portada de MP3 aparece como "video" con una sola imagen: no cuenta.
    tiene_video = any(
        s.get("codec_type") == "video"
        and s.get("disposition", {}).get("attached_pic", 0) == 0
        for s in datos.get("streams", [])
    )
    duracion = float(datos.get("format", {}).get("duration", 0) or 0)
    return duracion, tiene_video, "audio" in tipos


def detectar_silencios_texto(ruta, umbral_db=-30, minimo=0.5):
    """Corre silencedetect y devuelve el texto que imprime FFmpeg."""
    cmd = [buscar_programa("ffmpeg"), "-hide_banner", "-nostats", "-i", str(ruta),
           "-map", "0:a:0", "-af", f"silencedetect=noise={umbral_db}dB:d={minimo}",
           "-f", "null", "-"]
    r = _correr(cmd)
    if r.returncode != 0:
        raise ErrorCortador(f"Falló la detección de silencios: {r.stderr.strip()[-500:]}")
    return r.stderr


def exportar(entrada, salida, tramos, tiene_video, calidad_crf=20):
    """Crea el archivo nuevo solo con los tramos indicados.

    Nunca toca el archivo de entrada. La confirmación para pisar una salida
    existente se pide antes, en el programa principal.
    """
    filtro = construir_filtro(tramos, tiene_video=tiene_video, tiene_audio=True)
    if len(filtro) > 30000:
        raise ErrorCortador(
            "Hay demasiados cortes para una sola pasada. Probá con un --min-silencio "
            "más grande (por ejemplo 0.8)."
        )
    cmd = [buscar_programa("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
           "-i", str(entrada), "-filter_complex", filtro]
    if tiene_video:
        cmd += ["-map", "[v]", "-c:v", "libx264", "-preset", "veryfast",
                "-crf", str(calidad_crf), "-pix_fmt", "yuv420p"]
    cmd += ["-map", "[a]"]
    if tiene_video:
        cmd += ["-c:a", "aac", "-b:a", "192k"]
        if Path(salida).suffix.lower() in (".mp4", ".mov", ".m4v"):
            cmd += ["-movflags", "+faststart"]
    cmd.append(str(salida))
    r = _correr(cmd)
    if r.returncode != 0:
        raise ErrorCortador(f"Falló la exportación: {r.stderr.strip()[-800:]}")
