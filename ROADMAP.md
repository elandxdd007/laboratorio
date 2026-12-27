# Hoja de ruta del Laboratorio

**Lunes a viernes: un proyecto pequeño por día.** A las 6 de la tarde (hora de Texas) una tarea programada arma
una herramienta chica y completa en una sola sesión: código, prueba, README y subida a GitHub.

**Sábado y domingo: un proyecto grande.** Un programa que lleve los dos días, o una investigación tipo tesis.
El sábado se planifica y se arma la primera mitad; el domingo se termina, se prueba y se publica.

## Hechos

| Fecha | Proyecto | Qué hace |
|---|---|---|
| 2026-12-13 | [Kit PC](kit-pc-ia/) | 6 scripts de PowerShell para liberar disco, no suspender y chequear la salud de la PC |
| 2026-12-22 | [Cortador de silencios](cortador-silencios/) | Saca las pausas de un video o audio con FFmpeg y guarda una copia nueva (con modo solo-analizar) |
| 2026-12-23 | [Vertical 9:16](vertical-9-16/) | Pasa un video horizontal a vertical 1080x1920 con fondo desenfocado, franjas negras o recorte (FFmpeg) |
| 2026-12-26 | [Panel de salud de la PC](panel-salud/) | Página local que muestra en vivo CPU, RAM, placa NVIDIA, discos, red, procesos y avisos (Python + psutil) |
| 2026-12-25 | [Compresor para redes](compresor-redes/) | Achica un video para WhatsApp, Discord o Instagram (o a los MB que pidas) en dos pasadas con FFmpeg, sin tocar el original |
| 2026-12-27 | [Mini-SEAL](https://github.com/elandxdd007/mini-seal) | Investigación: réplica chica de SEAL (Qwen2.5 0.5B y 1.5B, LoRA, 40 pasajes de SQuAD). Entrenar con el pasaje gana a los self-edits del propio modelo a estas escalas; verificado por GLaDOS (410 chequeos, re-corrida exacta) |
| 2026-12-27 | [cazacarros](https://github.com/elandxdd007/cazacarros) | Buscador de carros usados para comprar, arreglar y revender: Marketcheck/eBay/NHTSA + modo manual, puntaje por ganancia neta (reparación propia, impuesto y ley de Texas), alertas Discord/Telegram, panel web y .exe. 4 Cris en paralelo + GLaDOS (2 vueltas, 260 pruebas) |

## En curso (fin de semana)

| Desde | Proyecto | Estado |
|---|---|---|

## En pausa

| Proyecto | Estado |
|---|---|
| [Subtítulos IA](subtitulos-ia/) | Núcleo listo (día 1 de 10). Sigue cuando haya un día libre de ideas o lo pida Santiago |
| Editor rápido para creadores (el grande) | Une cortador de silencios + vertical 9:16 + subtítulos + compresor. Arranca cuando esas piezas estén hechas |

## Banco de ideas (se toma la primera que no esté hecha)

1. ~~Cortador de silencios: saca las pausas de un video (auto-editor, Unlicense, o FFmpeg)~~ — hecho el 2026-12-22
2. ~~Vertical 9:16: pasa un video horizontal a vertical con fondo desenfocado (FFmpeg)~~ — hecho el 2026-12-23
3. ~~Compresor para redes: achica un video para WhatsApp, Discord o Instagram (FFmpeg)~~ — hecho el 2026-12-25
4. Extractor de audio: saca el audio de uno o muchos videos a MP3 (FFmpeg)
5. Renombrador por fecha: renombra fotos y videos con la fecha en que se tomaron (Python)
6. Buscador de duplicados: encuentra archivos repetidos por contenido y los lista, sin borrar (Python)
7. Organizador de Descargas: ordena la carpeta Descargas en subcarpetas por tipo (Python, con vista previa)
8. Convertidor a WebP: convierte muchas imágenes a WebP para webs más livianas (Python + Pillow)
9. Generador de miniaturas: arma miniaturas de YouTube con plantilla, texto y foto (Python + Pillow)
10. Tiempo de lectura de guiones: calcula cuánto dura un guion leído en voz alta (Python)

Si se terminan, se agregan ideas nuevas del mismo tipo: útiles para creadores o para la PC, que entren en una sesión.

## Banco de proyectos de fin de semana (se toma el primero que no esté hecho)

1. ~~Mini-SEAL~~ (hecho el 2026-12-27): réplica a escala chica de "Self-Adapting Language Models" del MIT en la RTX 4050, en inglés (ver mini-seal/PLAN.md) — en curso desde 2026-12-26
2. Subtítulos IA v1: terminar la herramienta de subtítulos (ver subtitulos-ia/PLAN.md), con transcripción real probada y subtítulos pegados al video
3. Investigación: "Whisper en español en una PC común": precisión y velocidad de cada modelo medidas en esta PC, con conclusiones y gráficos
4. Investigación: "IA local con una placa de video de 6 GB": qué modelos de texto, voz e imagen corren, cuánto tardan y para qué sirven, con pruebas propias
5. ~~Panel de salud de la PC en el navegador~~ — salió como proyecto chico el 2026-12-26
6. Gestor de gastos personal sin internet: cargar gastos, categorías y un resumen mensual con gráfico, guardado en un archivo local
7. Editor rápido para creadores, parte 1: una sola ventana que encadena las herramientas de video ya hechas

- Investigación: "Misma nota, distinta memoria": repetir con varias semillas el test de interferencia LoRA en SmolLM2-360M (https://huggingface.co/blog/TiGa-RCE/same-score-different-memory) y medir cuánto olvida cada modelo
- Investigación: "¿Min-p sirve?": reproducir en modelos chicos el análisis crítico del muestreo min-p aceptado en MLRC 2026 (https://blog.neurips.cc/2026/11/04/mlrc-2026-announcing-the-accepted-papers/)

Las investigaciones van en Markdown con fuentes enlazadas y mediciones propias reproducibles; nada inventado.

## Reglas para todo lo que se sube (el repositorio es público)

- Nada de contraseñas, claves, datos de clientes, del trabajo ni datos personales.
- No se suben videos, modelos de IA, entornos virtuales, binarios descargados ni archivos pesados (ver .gitignore).
- El código de terceros conserva su licencia y su crédito.
