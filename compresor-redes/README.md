# Compresor para redes

Achica un video para **mandarlo por WhatsApp, subirlo a Discord o publicarlo en Instagram**, sin que se vea mal.
Calcula solo el bitrate, la resolución y los cuadros por segundo para que el archivo entre en el límite de cada red,
y comprime en **dos pasadas** para clavar el tamaño.

- **No toca el original**: crea `<nombre>_whatsapp.mp4` (o `_discord`, `_instagram`, `_8mb`…) al lado.
- Si ese archivo ya existe, **pregunta antes de reemplazarlo**. Si la compresión falla a la mitad, el archivo que
  ya estaba no se pierde (se escribe primero en un `.parcial.mp4` y recién al final se renombra).
- Tiene un modo `--solo-analizar` que muestra el plan sin crear nada.
- Si el video **ya sirve tal cual** para ese destino, avisa y no hace nada.
- Si el video es demasiado largo para el tamaño pedido, **lo dice** (y cuántos MB necesitaría) en vez de sacar algo ilegible.
- Con poco lugar, **baja la resolución** (1080p → 720p → 480p → 360p) en vez de llenar la imagen de cuadraditos.
- Respeta videos verticales, de celular "acostados" (marca de rotación) y sin audio.

## Perfiles

| `--para` | Límite que usa | Resolución máx. (lado corto) | FPS máx. |
|---|---|---|---|
| `whatsapp` (por defecto) | 64 MB | 720p | 30 |
| `discord` | 20 MB | 1080p | 30 |
| `instagram` | sin límite de peso: techo de 5000 kb/s de video | 1080p | 60 |

Con `--mb N` le pedís el tamaño que quieras (por ejemplo `--mb 10` si tu Discord todavía tiene el límite viejo de 10 MB,
o `--mb 25` para mandarlo por correo).

De dónde salen los límites (revisados en diciembre de 2026; las redes los cambian seguido):

- **WhatsApp**: su ayuda oficial dice que el límite de video por defecto es 100 MB y 720p con conexión rápida, y 64 MB y
  480p con conexión lenta ([faq.whatsapp.com](https://faq.whatsapp.com/823886715479103/)). Se usa 64 MB para ir a lo seguro.
- **Discord**: sin Nitro, 20 MB por archivo desde agosto de 2026 (antes eran 10 MB)
  ([soporte de Discord](https://support.discord.com/hc/en-us/articles/25444343291031-File-Attachments-FAQ)).
- **Instagram**: MP4 con H.264 y AAC, recomendado 1080 px ([ayuda de Instagram](https://help.instagram.com/1038071743007909)).

El programa usa 1 MB = 1.000.000 bytes y deja un 6 % de margen, así el archivo nunca queda justo en el borde.

## Cómo se usa

```powershell
cd compresor-redes

# 1) Ver qué haría, sin crear nada
python a_redes.py "C:\Videos\mi_clip.mp4" --solo-analizar

# 2) Comprimir para WhatsApp (por defecto)
python a_redes.py "C:\Videos\mi_clip.mp4"

# Otras variantes
python a_redes.py "C:\Videos\mi_clip.mp4" --para discord
python a_redes.py "C:\Videos\mi_clip.mp4" --para instagram
python a_redes.py "C:\Videos\mi_clip.mp4" --mb 8 -o "C:\Videos\para_mandar.mp4"
python a_redes.py "C:\Videos\mi_clip.mp4" --para discord --rapido
```

Ejemplo real (video de prueba generado: 1920x1080, 60 fps, 30 s, 76,9 MB):

```
Original: ejemplo.mp4 - 1920x1080, 60 fps, 0:30, 76.9 MB, h264, con audio
Destino: discord (hasta 20 MB, lado corto máx. 1080 px, máx. 30 fps)
Plan: 1920x1080, 30 fps, video 4885 kb/s + audio 128 kb/s. Peso estimado: ~18.8 MB.
Comprimiendo a _prueba_manual\ejemplo_discord.mp4 (dos pasadas) ...
Listo: _prueba_manual\ejemplo_discord.mp4 - 19.0 MB (antes 76.9 MB, 75% menos)
```

Y si se lo pasás de nuevo a un resultado:

```
Original: ejemplo_whatsapp.mp4 - 1280x720, 30 fps, 0:30, 9.9 MB, h264, con audio
Destino: whatsapp (hasta 64 MB, lado corto máx. 720 px, máx. 30 fps)
Este video ya sirve tal cual para ese destino: no hace falta comprimirlo. No se creó nada.
```

### Opciones

| Opción | Qué hace | Por defecto |
|---|---|---|
| `--para` | `whatsapp`, `discord` o `instagram` | `whatsapp` |
| `--mb N` | Tamaño máximo en MB (reemplaza el del perfil) | el del perfil |
| `-o archivo` | Nombre de la salida (`.mp4`, `.m4v` o `.mov`) | `<nombre>_<perfil>.mp4` |
| `--rapido` | Comprime más rápido (preset `veryfast` en vez de `medium`), con algo menos de calidad | — |
| `--solo-analizar` | Solo muestra el plan, sin crear nada | — |
| `--forzar` | Comprime aunque el video ya sirva tal cual | — |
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
cd compresor-redes
python -m unittest -v
```

Resultado: **32 pruebas, todas OK** en Windows 11, Python 3.14 y FFmpeg 9.1 de gyan.dev (tardan ~40 s).

- **21 pruebas de lógica** (`tests/test_nucleo.py`): perfiles y `--mb`, lectura de FPS (`30000/1001`), redondeo a pares,
  escalado sin agrandar (horizontal y vertical), cálculo de bitrate para un tamaño, escalera de resoluciones y techos,
  rotación de celular y píxeles no cuadrados, que baje de 60 a 30 fps, que no le dé más bitrate que el original,
  aviso cuando no entra, y cuándo un video "ya sirve tal cual".
- **11 pruebas reales con FFmpeg** (`tests/test_real.py`): generan en una carpeta temporal videos de prueba con ruido
  (para que pesen) y comprueban que:
  - con `--mb 0.5` el resultado pesa 0,5 MB o menos, es H.264 + AAC, dura lo mismo y bajó a 30 fps;
  - el perfil WhatsApp pasa un 1080p a 1280x720; Instagram mantiene los 60 fps;
  - un video vertical sigue vertical y uno sin audio sale sin audio, los dos dentro del tamaño;
  - el original queda intacto byte por byte;
  - un video que ya sirve no se toca, y uno imposible de achicar avisa y no crea nada;
  - `--solo-analizar` no crea nada;
  - si la salida ya existe y se contesta "n", no se toca; con "s", se reemplaza y no queda el `.parcial`;
  - no deja usar el mismo archivo como entrada y salida.

Además se hizo una prueba a tamaño completo con un video generado (1920x1080, 60 fps, 30 s, 76,9 MB):

| Comando | Resultado | Tiempo en esta PC |
|---|---|---|
| (por defecto, WhatsApp) | 1280x720, 30 fps, **9,9 MB** | ~25 s |
| `--para discord` | 1920x1080, 30 fps, **19,0 MB** (límite 20) | ~30 s |
| `--para instagram` | 1920x1080, 60 fps, **19,3 MB** | ~45 s |
| `--mb 8` | 1280x720, 30 fps, **7,5 MB** | ~21 s |
| `--solo-analizar --para discord --mb 2` | plan de 640x360 a ~1,9 MB, sin crear nada | 0 s |

Si FFmpeg no está instalado, las pruebas reales se saltan (y lo dicen).

## Cómo funciona

1. `ffprobe` lee el tamaño real (con rotación), la duración, los FPS, los códecs, el peso y el bitrate del original.
2. Se calcula el bitrate que entra en el límite: `MB × 8 × 0,94 ÷ segundos`, menos el audio (128 kb/s, o 64 si hay poco lugar).
3. Con ese bitrate se elige la resolución (≥2500 kb/s → 1080p, ≥1000 → 720p, ≥500 → 480p, ≥250 → 360p) sin pasar la del
   perfil ni agrandar el original, y se aplica un techo para no gastar peso de más (5000 kb/s en 1080p, 2500 en 720p…).
4. FFmpeg comprime en dos pasadas con H.264 (`libx264`, preset `medium`) y audio AAC, con `+faststart` para que el video
   arranque rápido al abrirlo en el celular.
5. Si por algún motivo el archivo se pasa del límite, reintenta una vez con menos bitrate; si igual se pasa, lo avisa.

## Para una v2

- Comprimir una carpeta entera de una vez.
- Usar la placa de video (NVENC) para que sea mucho más rápido.
- Perfiles para TikTok, Telegram y correo, y uno de "calidad máxima" para subir a YouTube.
- Recortar el video (desde/hasta) cuando no entra en el tamaño.
- Una barra de progreso mientras comprime.

## Créditos y licencias

- [FFmpeg](https://ffmpeg.org) — LGPL/GPL. Se usa como programa aparte (no se incluye en este repositorio).
  Builds para Windows de [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) (GPL v3), que traen el codificador
  [x264](https://www.videolan.org/developers/x264.html) (GPL).
- Código de esta carpeta: © 2026 elandxdd007 (ver la licencia en el README principal del Laboratorio).
