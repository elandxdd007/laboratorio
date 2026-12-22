"""
Núcleo de la herramienta de subtítulos.

Toma un video o audio, lo transcribe con faster-whisper (licencia MIT) y arma
subtítulos cortos, al estilo de Shorts, TikTok y Reels: pocas palabras por
pantalla, cortadas donde la persona hace una pausa o termina una frase.

Uso desde la consola:
    python -m subtitulos.nucleo video.mp4
    python -m subtitulos.nucleo video.mp4 --modelo small --palabras 4
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

# ---------------------------------------------------------------------------
# Estructuras
# ---------------------------------------------------------------------------


@dataclass
class Palabra:
    texto: str
    inicio: float
    fin: float


@dataclass
class Bloque:
    """Un subtítulo: lo que aparece en pantalla de una vez."""
    inicio: float
    fin: float
    texto: str


# ---------------------------------------------------------------------------
# Armado de bloques (lógica pura, sin IA: se puede probar sola)
# ---------------------------------------------------------------------------

FIN_DE_FRASE = (".", "?", "!", "…", "¿", "¡")


def armar_bloques(
    palabras: list[Palabra],
    max_palabras: int = 4,
    max_caracteres: int = 28,
    pausa_corte: float = 0.6,
    duracion_minima: float = 0.4,
) -> list[Bloque]:
    """Agrupa palabras en bloques cortos para pantalla vertical.

    Corta un bloque cuando:
      - llega a max_palabras,
      - agregar la palabra pasaría de max_caracteres,
      - hay una pausa mayor a pausa_corte segundos antes de la palabra,
      - la palabra anterior terminó una frase (punto, signo de pregunta, etc.).
    """
    bloques: list[Bloque] = []
    actual: list[Palabra] = []

    def cerrar():
        if not actual:
            return
        texto = " ".join(p.texto for p in actual).strip()
        bloques.append(Bloque(actual[0].inicio, actual[-1].fin, texto))
        actual.clear()

    for p in palabras:
        t = p.texto.strip()
        if not t:
            continue
        p = Palabra(t, p.inicio, p.fin)
        if actual:
            ultima = actual[-1]
            largo = len(" ".join(x.texto for x in actual)) + 1 + len(t)
            if (
                len(actual) >= max_palabras
                or largo > max_caracteres
                or (p.inicio - ultima.fin) > pausa_corte
                or ultima.texto.endswith(FIN_DE_FRASE)
            ):
                cerrar()
        actual.append(p)
    cerrar()

    # Que ningún bloque dure tan poco que no se alcance a leer, sin pisar al siguiente.
    for i, b in enumerate(bloques):
        if b.fin - b.inicio < duracion_minima:
            limite = bloques[i + 1].inicio if i + 1 < len(bloques) else b.inicio + duracion_minima
            b.fin = min(b.inicio + duracion_minima, limite)
    return bloques


def _tiempo_srt(segundos: float) -> str:
    ms = int(round(max(0.0, segundos) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def a_srt(bloques: list[Bloque], mayusculas: bool = False) -> str:
    lineas = []
    for i, b in enumerate(bloques, 1):
        texto = b.texto.upper() if mayusculas else b.texto
        lineas.append(f"{i}\n{_tiempo_srt(b.inicio)} --> {_tiempo_srt(b.fin)}\n{texto}\n")
    return "\n".join(lineas)


# ---------------------------------------------------------------------------
# Transcripción (usa faster-whisper)
# ---------------------------------------------------------------------------


def elegir_dispositivo() -> tuple[str, str]:
    """Usa la placa NVIDIA si está disponible; si no, el procesador."""
    try:
        import ctranslate2
        if ctranslate2.get_cuda_device_count() > 0:
            return "cuda", "float16"
    except Exception:
        pass
    return "cpu", "int8"


def transcribir(
    ruta: str | os.PathLike,
    modelo: str = "small",
    idioma: str | None = "es",
    carpeta_modelos: str | None = None,
    al_avanzar=None,
) -> tuple[list[Palabra], dict]:
    """Devuelve las palabras con sus tiempos y datos del proceso.

    al_avanzar(fraccion, texto) se llama a medida que avanza (para la ventana).
    """
    from faster_whisper import WhisperModel

    dispositivo, precision = elegir_dispositivo()
    try:
        m = WhisperModel(modelo, device=dispositivo, compute_type=precision, download_root=carpeta_modelos)
    except Exception:
        # Si la placa de video falla (faltan librerías de CUDA), se sigue con el procesador.
        dispositivo, precision = "cpu", "int8"
        m = WhisperModel(modelo, device=dispositivo, compute_type=precision, download_root=carpeta_modelos)

    segmentos, info = m.transcribe(
        str(ruta),
        language=idioma,
        word_timestamps=True,
        vad_filter=True,
        beam_size=5,
    )
    palabras: list[Palabra] = []
    for seg in segmentos:
        for w in seg.words or []:
            palabras.append(Palabra(w.word, w.start, w.end))
        if al_avanzar and info.duration:
            al_avanzar(min(1.0, seg.end / info.duration), seg.text.strip())
    datos = {
        "idioma": info.language,
        "duracion": info.duration,
        "dispositivo": dispositivo,
        "modelo": modelo,
    }
    return palabras, datos


def generar_srt(
    ruta_video: str | os.PathLike,
    salida: str | os.PathLike | None = None,
    modelo: str = "small",
    idioma: str | None = "es",
    max_palabras: int = 4,
    mayusculas: bool = False,
    al_avanzar=None,
) -> tuple[Path, dict]:
    ruta_video = Path(ruta_video)
    salida = Path(salida) if salida else ruta_video.with_suffix(".srt")
    t0 = time.time()
    palabras, datos = transcribir(ruta_video, modelo=modelo, idioma=idioma, al_avanzar=al_avanzar)
    bloques = armar_bloques(palabras, max_palabras=max_palabras)
    salida.write_text(a_srt(bloques, mayusculas=mayusculas), encoding="utf-8")
    datos.update({"bloques": len(bloques), "segundos_proceso": round(time.time() - t0, 1)})
    return salida, datos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Genera subtítulos .srt cortos para redes.")
    ap.add_argument("video", help="Video o audio de entrada")
    ap.add_argument("--salida", help="Archivo .srt de salida (por defecto, al lado del video)")
    ap.add_argument("--modelo", default="small", help="tiny, base, small, medium, large-v3 (más grande = mejor y más lento)")
    ap.add_argument("--idioma", default="es", help="Código de idioma (es, en, pt...). 'auto' para detectar")
    ap.add_argument("--palabras", type=int, default=4, help="Máximo de palabras por subtítulo")
    ap.add_argument("--mayusculas", action="store_true", help="Subtítulos en MAYÚSCULAS")
    a = ap.parse_args(argv)

    def avance(f, texto):
        print(f"  {f*100:5.1f}%  {texto[:70]}", flush=True)

    idioma = None if a.idioma == "auto" else a.idioma
    ruta, datos = generar_srt(a.video, a.salida, a.modelo, idioma, a.palabras, a.mayusculas, avance)
    print(f"\nListo: {ruta}")
    print(f"{datos['bloques']} subtítulos · {datos['duracion']:.0f} s de video · "
          f"{datos['segundos_proceso']} s de proceso · {datos['dispositivo']} · modelo {datos['modelo']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
