# Panel de salud de la PC

Una página en tu navegador que muestra **en vivo** cómo está tu PC: procesador, memoria RAM, placa de video
NVIDIA (temperatura, uso, memoria y consumo), discos, red, los programas que más memoria usan y avisos cuando
algo se pasa de rango. Se actualiza cada 2 segundos y guarda los últimos 2 minutos en gráficos.

- **Solo lee:** no cierra programas ni cambia nada.
- **Privado:** el servidor escucha únicamente en `127.0.0.1`, así que solo se ve desde tu propia PC.
- **Liviano:** Python + una sola librería (psutil). Sin internet ni cuentas.

## Cómo se usa

1. Tené Python 3 instalado (python.org).
2. Doble clic en **`iniciar.cmd`**. La primera vez prepara todo solo (un minuto) y después abre el navegador en
   `http://127.0.0.1:8765/`.
3. Para cerrarlo, cerrá la ventana negra.

Desde la consola: `python -m panel.servidor --puerto 8800 --no-abrir`

## Avisos

| Qué | Atención | Crítico |
|---|---|---|
| Procesador | 80 % | 95 % |
| Memoria RAM | 85 % | 95 % |
| Cada disco | 85 % | 95 % |
| Temperatura de la placa de video | 80 °C | 90 °C |
| Batería desenchufada | 20 % | 10 % |
| Días encendida sin reiniciar | 14 días | — |

## Cómo se probó

`python -m unittest discover -s tests -v`: 12 pruebas (formatos, umbrales, lectura de `nvidia-smi`, lectura real
del sistema y el servidor respondiendo la página y la API). Probado en Windows 11 con una RTX 4050 y en Linux.

## Créditos

- [psutil](https://github.com/giampaolo/psutil) (licencia BSD-3-Clause) para leer el sistema.
- `nvidia-smi`, que viene con el driver de NVIDIA, para la placa de video.

## En camino (v2)

Temperatura del procesador, historial que no se pierda al recargar y exportar un reporte en texto.
