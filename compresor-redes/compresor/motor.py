"""Todo lo que habla con FFmpeg: buscarlo, leer el video y comprimir en dos pasadas."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .nucleo import ErrorCompresor, leer_fps, medidas_visibles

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
    raise ErrorCompresor(
        f"No encontré {nombre}. Instalá FFmpeg (ver README) o poné la carpeta "
        f"de los .exe en la variable FFMPEG_DIR."
    )


def _correr(cmd, cwd=None):
    return subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd
    )


def info_video(ruta):
    """Lee el video con ffprobe y devuelve un dict con lo que necesita el plan."""
    cmd = [buscar_programa("ffprobe"), "-v", "error", "-show_format",
           "-show_streams", "-of", "json", str(ruta)]
    r = _correr(cmd)
    if r.returncode != 0:
        raise ErrorCompresor(f"FFmpeg no pudo leer el archivo: {r.stderr.strip()}")
    datos = json.loads(r.stdout or "{}")
    streams = datos.get("streams", [])
    # Una portada de MP3 aparece como "video" con una sola imagen: no cuenta.
    videos = [s for s in streams if s.get("codec_type") == "video"
              and s.get("disposition", {}).get("attached_pic", 0) == 0]
    if not videos:
        raise ErrorCompresor("El archivo no tiene video.")
    v = videos[0]
    audios = [s for s in streams if s.get("codec_type") == "audio"]
    ancho, alto = medidas_visibles(v)
    formato = datos.get("format", {})
    duracion = float(formato.get("duration", 0) or 0)
    tamano = int(formato.get("size", 0) or 0) or Path(ruta).stat().st_size

    # Bitrate del video: el del stream si está; si no, el total menos el audio.
    video_kbps = float(v.get("bit_rate", 0) or 0) / 1000
    if not video_kbps:
        total = float(formato.get("bit_rate", 0) or 0) / 1000
        audio = sum(float(a.get("bit_rate", 0) or 0) for a in audios) / 1000
        video_kbps = max(0.0, total - audio)

    return {
        "ancho": ancho,
        "alto": alto,
        "duracion": duracion,
        "fps": leer_fps(v.get("avg_frame_rate")) or leer_fps(v.get("r_frame_rate")),
        "codec": v.get("codec_name"),
        "codec_audio": audios[0].get("codec_name") if audios else None,
        "tiene_audio": bool(audios),
        "tamano_bytes": tamano,
        "video_kbps": video_kbps,
    }


def _filtro(plan):
    partes = [f"scale={plan['ancho']}:{plan['alto']}:flags=lanczos", "setsar=1"]
    if plan["fps"]:
        partes.append(f"fps={plan['fps']}")
    partes.append("format=yuv420p")
    return ",".join(partes)


def comprimir(entrada, salida, plan, preset="medium"):
    """Comprime en dos pasadas (H.264 + AAC) para clavar el tamaño. Nunca toca la entrada.

    Escribe primero en un archivo temporal al lado de la salida y recién al final lo
    renombra: si algo falla, un archivo que ya existía no se pierde.
    Devuelve el tamaño final en bytes.
    """
    ffmpeg = buscar_programa("ffmpeg")
    salida = Path(salida)
    temporal = salida.with_name(salida.stem + ".parcial" + salida.suffix)
    base = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(Path(entrada).resolve()),
            "-map", "0:v:0", "-vf", _filtro(plan),
            "-c:v", "libx264", "-preset", preset, "-b:v", f"{plan['video_kbps']}k"]
    with tempfile.TemporaryDirectory(prefix="compresor_") as carpeta:
        # La pasada 1 solo mide el video; su registro queda en la carpeta temporal.
        pasada1 = base + ["-pass", "1", "-passlogfile", "pasada", "-an", "-f", "null", os.devnull]
        r = _correr(pasada1, cwd=carpeta)
        if r.returncode != 0:
            raise ErrorCompresor(f"Falló la primera pasada: {r.stderr.strip()[-800:]}")
        pasada2 = base + ["-pass", "2", "-passlogfile", "pasada"]
        if plan["audio_kbps"]:
            pasada2 += ["-map", "0:a:0", "-c:a", "aac", "-b:a", f"{plan['audio_kbps']}k"]
        pasada2 += ["-movflags", "+faststart", str(temporal.resolve())]
        r = _correr(pasada2, cwd=carpeta)
        if r.returncode != 0:
            if temporal.exists():
                temporal.unlink()  # es un archivo nuestro a medio hacer, no del usuario
            raise ErrorCompresor(f"Falló la compresión: {r.stderr.strip()[-800:]}")
    os.replace(temporal, salida)
    return salida.stat().st_size
