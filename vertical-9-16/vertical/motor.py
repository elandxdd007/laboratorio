"""Todo lo que habla con FFmpeg: buscarlo, leer el video y exportar."""

import json
import os
import shutil
import subprocess
from pathlib import Path

from .nucleo import ErrorVertical, medidas_visibles

# Carpeta "herramientas" del Laboratorio (dos niveles arriba de este archivo).
_HERRAMIENTAS = Path(__file__).resolve().parents[2] / "herramientas"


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
    raise ErrorVertical(
        f"No encontré {nombre}. Instalá FFmpeg (ver README) o poné la carpeta "
        f"de los .exe en la variable FFMPEG_DIR."
    )


def _correr(cmd):
    return subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )


def info_video(ruta):
    """Devuelve un dict con ancho, alto (como se ve), duracion y tiene_audio."""
    cmd = [buscar_programa("ffprobe"), "-v", "error", "-show_format",
           "-show_streams", "-of", "json", str(ruta)]
    r = _correr(cmd)
    if r.returncode != 0:
        raise ErrorVertical(f"FFmpeg no pudo leer el archivo: {r.stderr.strip()}")
    datos = json.loads(r.stdout or "{}")
    streams = datos.get("streams", [])
    # Una portada de MP3 aparece como "video" con una sola imagen: no cuenta.
    videos = [s for s in streams if s.get("codec_type") == "video"
              and s.get("disposition", {}).get("attached_pic", 0) == 0]
    if not videos:
        raise ErrorVertical("El archivo no tiene video.")
    ancho, alto = medidas_visibles(videos[0])
    return {
        "ancho": ancho,
        "alto": alto,
        "duracion": float(datos.get("format", {}).get("duration", 0) or 0),
        "tiene_audio": any(s.get("codec_type") == "audio" for s in streams),
    }


def exportar(entrada, salida, filtro, tiene_audio, calidad_crf=20):
    """Crea el video vertical. Nunca toca el archivo de entrada.

    La confirmación para pisar una salida existente se pide antes, en el programa principal.
    """
    cmd = [buscar_programa("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
           "-i", str(entrada), "-filter_complex", filtro,
           "-map", "[v]", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(calidad_crf)]
    if tiene_audio:
        cmd += ["-map", "0:a:0", "-c:a", "aac", "-b:a", "192k"]
    if Path(salida).suffix.lower() in (".mp4", ".mov", ".m4v"):
        cmd += ["-movflags", "+faststart"]
    cmd.append(str(salida))
    r = _correr(cmd)
    if r.returncode != 0:
        raise ErrorVertical(f"Falló la exportación: {r.stderr.strip()[-800:]}")
