# Panel de salud de la PC — plan (proyecto de fin de semana)

**Objetivo:** una página en el navegador que muestra en vivo cómo está la PC (procesador, memoria, placa de
video, discos, red, procesos y avisos), sin instalar nada raro y sin que nadie de afuera pueda verla.

**Alcance (2 sesiones):** solo lectura. Nada de cerrar procesos ni cambiar configuraciones.

## Pasos

| # | Paso | Estado |
|---|---|---|
| 1 | Recolector de datos (psutil + nvidia-smi) con avisos por umbral | Hecho (sábado) |
| 2 | Servidor local en 127.0.0.1 con /api/estado y la página | Hecho (sábado) |
| 3 | Página: tarjetas, barras, gráficos de los últimos 2 minutos, avisos | Hecho (sábado) |
| 4 | Pruebas: formatos, niveles, lectura de nvidia-smi, recolección real y servidor | Hecho (sábado) |
| 5 | Lanzador de doble clic (iniciar.cmd) | Hecho (sábado), falta probar desde cero |
| 6 | Temperatura del procesador (en Windows necesita permisos de administrador o un programa aparte: investigar y documentar opciones sin instalar nada) | Pendiente (domingo) |
| 7 | Historial que sobreviva a recargar la página y botón para exportar un reporte en texto | Pendiente (domingo) |
| 8 | README final con captura de pantalla y prueba desde una carpeta limpia | Pendiente (domingo) |

## Registro

- 2026-12-26 (sábado): pasos 1 a 5. 12 pruebas pasan en Linux (nube) y en Windows (la PC). Captura en la nube OK.
