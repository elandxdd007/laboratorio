# Cortador de silencios

Saca las pausas de un video o de un audio y guarda una copia nueva, lista para subir.
Ideal para clases, tutoriales, podcasts o videos hablados donde quedan huecos entre frase y frase.

- **No toca el original**: crea `<nombre>_sin_silencios.<ext>` al lado.
- Si ese archivo ya existe, **pregunta antes de reemplazarlo**.
- Tiene un modo `--solo-analizar` que muestra qué cortaría sin crear nada.
- Funciona con video (mp4, mov, mkv…) y con audio solo (mp3, wav, m4a…).

## Cómo se usa

```powershell
cd cortador-silencios

# 1) Ver qué cortaría, sin crear nada
python cortar_silencios.py "C:\Videos\mi_clase.mp4" --solo-analizar

# 2) Cortar de verdad
python cortar_silencios.py "C:\Videos\mi_clase.mp4"
```

Ejemplo real (video de prueba de 9 s con tres pausas de 1 s):

```
Analizando ejemplo.mp4 (0:09)...
Pausas encontradas: 3
  - 0:02 a 0:03 (1.00 s)
  - 0:05 a 0:06 (1.00 s)
  - 0:08 a 0:09 (1.00 s)
Duración: 0:09 -> 0:06.75 (se ahorran 2.2 s)
Exportando a _prueba_manual\ejemplo_sin_silencios.mp4 ...
Listo: _prueba_manual\ejemplo_sin_silencios.mp4
```

### Opciones

| Opción | Qué hace | Por defecto |
|---|---|---|
| `-o archivo` | Nombre del archivo de salida | `<nombre>_sin_silencios.<ext>` |
| `--umbral -30` | Volumen (dB) por debajo del cual es "silencio". Más negativo = corta menos (útil si hay música de fondo baja) | `-30` |
| `--min-silencio 0.5` | Segundos mínimos que tiene que durar una pausa para cortarla | `0.5` |
| `--margen 0.15` | Segundos de pausa que se dejan antes y después de cada frase para que no suene cortado | `0.15` |
| `--solo-analizar` | Solo lista las pausas y la duración final | — |
| `--si` | No pregunta: reemplaza la salida si ya existe | — |

Consejos: si corta palabras, subí `--margen` a `0.25`; si corta poco porque hay ruido de fondo, probá `--umbral -25`.

## Requisitos

- Windows 10/11 (también corre en Linux/macOS).
- Python 3.10 o más nuevo (probado con Python 3.14). **No necesita paquetes extra.**
- **FFmpeg** (`ffmpeg.exe` y `ffprobe.exe`). El programa los busca, en este orden:
  1. la carpeta indicada en la variable de entorno `FFMPEG_DIR`;
  2. el `PATH` de Windows;
  3. la carpeta `herramientas\` del Laboratorio (al lado de esta carpeta).

### Cómo instalar FFmpeg

Opción fácil (sin tocar nada del sistema):

1. Bajá `ffmpeg-release-essentials.zip` de <https://www.gyan.dev/ffmpeg/builds/>.
2. Descomprimilo dentro de `laboratorio\herramientas\` (esa carpeta no se sube a GitHub).
3. Listo: el programa encuentra solo `ffmpeg.exe` y `ffprobe.exe`.

Otra opción: `winget install Gyan.FFmpeg` (queda en el PATH para todos los programas).

## Cómo se probó

```powershell
cd cortador-silencios
python -m unittest -v
```

- **13 pruebas de lógica** (`tests/test_nucleo.py`): lectura de la salida de FFmpeg, cálculo de tramos con margen,
  silencios al principio y al final, archivos sin pausas o todo en silencio, y armado del filtro.
- **5 pruebas reales con FFmpeg** (`tests/test_real.py`): generan en una carpeta temporal un video de prueba
  (imagen de prueba + tono de 2 s y 1 s de silencio, tres veces = 9 s) y un `.wav` con el mismo patrón, y comprueban que:
  - el video sale con imagen y audio y dura ~6,5 s (9 s menos las pausas, dejando 0,1 s de margen);
  - el original queda intacto;
  - `--solo-analizar` no crea ningún archivo;
  - si la salida ya existe y se contesta "n", no se toca; con "s", se reemplaza;
  - no deja usar el mismo archivo como entrada y salida.

Si FFmpeg no está instalado, las pruebas reales se saltan (y lo dicen).

## Cómo funciona

1. `ffprobe` lee la duración y si el archivo tiene video y audio.
2. El filtro `silencedetect` de FFmpeg lista las pausas.
3. Se calculan los tramos que se quedan (dejando el margen) y se pegan con `select`/`aselect`.
4. El video se vuelve a codificar en H.264 (`-preset veryfast -crf 20`) y el audio en AAC 192 kb/s.

## Para una v2

- Exportar los cortes como lista para editores (EDL / marcadores de DaVinci Resolve o Premiere) en vez de renderizar.
- Detectar muletillas ("eh…", "este…") con transcripción (se puede reutilizar Subtítulos IA).
- Procesar una carpeta entera de una vez.
- Usar la placa de video para exportar más rápido (NVENC).

## Créditos y licencias

- [FFmpeg](https://ffmpeg.org) — LGPL/GPL. Se usa como programa aparte (no se incluye en este repositorio).
  Builds para Windows de [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) (GPL v3).
- La idea de cortar silencios automáticamente está inspirada en [auto-editor](https://github.com/WyattBlue/auto-editor)
  (Unlicense); este código no usa ni copia código de auto-editor.
- Código de esta carpeta: © 2026 elandxdd007 (ver la licencia en el README principal del Laboratorio).
