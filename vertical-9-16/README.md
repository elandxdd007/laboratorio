# Vertical 9:16

Pasa un video horizontal a **vertical 9:16** (1080x1920) para YouTube Shorts, Instagram Reels o TikTok,
sin que se pierda nada de la imagen: el video queda entero al centro y el fondo se llena con el mismo video
ampliado y desenfocado.

- **No toca el original**: crea `<nombre>_vertical.mp4` al lado.
- Si ese archivo ya existe, **pregunta antes de reemplazarlo**.
- Tiene un modo `--solo-analizar` que muestra qué haría sin crear nada.
- Si el video **ya es vertical**, avisa y no hace nada.
- Respeta los videos de celular que vienen "acostados" (marca de rotación) y los de píxeles no cuadrados.
- Tres estilos:

| Modo | Cómo queda |
|---|---|
| `desenfocado` (por defecto) | Video entero al centro + fondo con el mismo video desenfocado y un poco más oscuro |
| `negro` | Video entero al centro + franjas negras arriba y abajo |
| `recorte` | Llena toda la pantalla recortando el centro (se pierden los costados: ~68% del ancho en un 16:9) |

## Cómo se usa

```powershell
cd vertical-9-16

# 1) Ver qué haría, sin crear nada
python a_vertical.py "C:\Videos\mi_clip.mp4" --solo-analizar

# 2) Convertir (fondo desenfocado, 1080x1920)
python a_vertical.py "C:\Videos\mi_clip.mp4"

# Otras variantes
python a_vertical.py "C:\Videos\mi_clip.mp4" --modo negro
python a_vertical.py "C:\Videos\mi_clip.mp4" --modo recorte --tamano 720
python a_vertical.py "C:\Videos\mi_clip.mp4" --desenfoque 40 --oscurecer 0.25 -o "C:\Videos\short.mp4"
```

Ejemplo real (video de prueba de 1920x1080 y 10 s):

```
Original: ejemplo.mp4 - 1920x1080 (horizontal), 0:10, con audio
Salida: 1080x1920, modo desenfocado: el video entero al centro y, de fondo, el mismo video ampliado y desenfocado.
El video entero queda en 1080x606, centrado (franjas de 656 px arriba y abajo).
Exportando a _prueba_manual\ejemplo_vertical.mp4 ...
Listo: _prueba_manual\ejemplo_vertical.mp4
```

Y si se lo pasás de nuevo al resultado:

```
Original: ejemplo_vertical.mp4 - 1080x1920 (vertical), 0:10, con audio
Este video ya es vertical 9:16: no hace falta convertirlo. No se creó nada.
```

### Opciones

| Opción | Qué hace | Por defecto |
|---|---|---|
| `-o archivo` | Nombre del archivo de salida (`.mp4`, `.mov`, `.m4v` o `.mkv`) | `<nombre>_vertical.mp4` |
| `--modo` | `desenfocado`, `negro` o `recorte` | `desenfocado` |
| `--tamano` | Tamaño de salida: `1080x1920`, `720x1280`… o los atajos `1080`, `720`, `540` | `1080x1920` |
| `--desenfoque 20` | Cuánto se desenfoca el fondo (1 a 100) | `20` |
| `--oscurecer 0.10` | Cuánto se oscurece el fondo para que resalte el video (0 a 0.5) | `0.10` |
| `--solo-analizar` | Solo muestra el plan, sin crear nada | — |
| `--forzar` | Convierte aunque el video ya sea vertical (por ejemplo, para cambiarle el tamaño) | — |
| `--si` | No pregunta: reemplaza la salida si ya existe | — |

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
cd vertical-9-16
python -m unittest -v
```

Resultado: **30 pruebas, todas OK** (Windows 11, Python 3.14, FFmpeg 9.1 de gyan.dev).

- **20 pruebas de lógica** (`tests/test_nucleo.py`): lectura del tamaño y atajos, rechazo de tamaños impares u horizontales,
  rotación de celular y píxeles no cuadrados, detección de video ya vertical, cálculo del encuadre (16:9, 4:3, cuadrado,
  siempre en números pares), armado del filtro de cada modo y valores fuera de rango.
- **10 pruebas reales con FFmpeg** (`tests/test_real.py`): generan en una carpeta temporal un video de prueba de 640x360
  (imagen de prueba + tono), lo convierten y comprueban que:
  - los tres modos salen en 360x640, con audio y con la misma duración (3 s);
  - en modo `negro` la franja de arriba es negra y en `desenfocado` no (se mide el brillo de un cuadro);
  - el original queda intacto byte por byte;
  - un video sin audio sale bien y sin audio;
  - un video que ya es vertical no se toca;
  - `--solo-analizar` no crea nada;
  - si la salida ya existe y se contesta "n", no se toca; con "s", se reemplaza;
  - no deja usar el mismo archivo como entrada y salida.

Además se hizo una prueba a tamaño completo con un video de ejemplo generado (1920x1080, 10 s): los tres modos salieron
en 1080x1920 con audio y 10 s exactos; el modo desenfocado tardó ~10 s en esta PC.

Si FFmpeg no está instalado, las pruebas reales se saltan (y lo dicen).

## Cómo funciona

1. `ffprobe` lee el tamaño real del video (con rotación), la duración y si tiene audio.
2. Se calcula dónde va el video dentro del cuadro de 1080x1920 (todo en números pares, como pide H.264).
3. Un solo filtro de FFmpeg arma la imagen:
   - **desenfocado**: `split` → fondo (`scale` + `crop` + `gblur` + `eq`) y frente (`scale`) → `overlay` al centro;
   - **negro**: `scale` + `pad`;
   - **recorte**: `scale` + `crop` al centro.
4. El video se codifica en H.264 (`-preset veryfast -crf 20`) y el audio en AAC 192 kb/s.

## Para una v2

- Elegir qué parte se ve en modo `recorte` (izquierda, derecha o siguiendo la cara con detección automática).
- Agrandar un poco el video del frente (zoom) para que ocupe más pantalla.
- Fondo con color o imagen propia en vez del video desenfocado.
- Procesar una carpeta entera de una vez.
- Exportar con la placa de video (NVENC) para que sea más rápido.

## Créditos y licencias

- [FFmpeg](https://ffmpeg.org) — LGPL/GPL. Se usa como programa aparte (no se incluye en este repositorio).
  Builds para Windows de [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) (GPL v3).
- Código de esta carpeta: © 2026 elandxdd007 (ver la licencia en el README principal del Laboratorio).
