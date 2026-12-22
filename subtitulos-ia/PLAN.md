# Proyecto: Subtítulos automáticos (nombre de marca pendiente)

Producto chico para vender en Gumroad: arrastrás un video y te da subtítulos en español
estilo Shorts/TikTok/Reels, en archivo .srt o pegados al video. Funciona sin internet
(después de bajar el modelo la primera vez) y sin claves de API. Pago único.

**Base:** faster-whisper (MIT, SYSTRAN) + modelos Whisper (MIT, OpenAI) + ffmpeg.
**Reglas de licencia:** dejar los avisos MIT de faster-whisper y Whisper dentro del producto;
ffmpeg va como programa aparte con su licencia y el link a su código fuente.
**Regla de trabajo:** un paso por día, que se pueda hacer en una sesión. Cada día se anota abajo.

## Hoja de ruta

| Día | Paso | Estado |
|---|---|---|
| 1 | Núcleo: video → .srt con bloques cortos (3-4 palabras). Pruebas de la lógica | Hecho en la nube; falta probar la transcripción real en la PC |
| 2 | Probar en la PC: instalar dependencias en un entorno propio y transcribir un video de prueba | Pendiente |
| 3 | Subtítulos pegados al video (estilo TikTok: letra grande, borde, centrados) con ffmpeg | Pendiente |
| 4 | Ventana en español: arrastrar video, elegir estilo y tamaño, botón "Generar", barra de avance | Pendiente |
| 5 | Usar la placa NVIDIA si está (más rápido) y probar velocidades | Pendiente |
| 6 | Marca: nombre, logo, colores (elamigos elige el nombre) | Pendiente — necesita a elamigos |
| 7 | Empaquetar en un .exe e instalador para Windows | Pendiente |
| 8 | Guía PDF, portada y texto de venta | Pendiente |
| 9 | Prueba final como comprador (PC limpia o carpeta nueva) | Pendiente |
| 10 | Subir a Gumroad (elamigos crea la cuenta y publica) | Pendiente — necesita a elamigos |

## Registro diario

- **2026-12-22 (día 1):** núcleo `subtitulos/nucleo.py` (transcribe con faster-whisper, arma bloques
  de hasta 4 palabras / 28 caracteres, corta en pausas y fin de frase, exporta .srt). 8 pruebas de la
  lógica de bloques pasan. No se pudo probar la transcripción en la nube (no hay acceso a Hugging Face
  para bajar el modelo): se prueba en la PC el día 2.
