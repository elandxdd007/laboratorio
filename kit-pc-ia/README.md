# Kit PC — Automatiza tu PC con IA

6 scripts de PowerShell para Windows 10 y 11. Ninguno borra ni cambia nada sin mostrarte antes qué va a
hacer y pedirte que escribas **SI**.

| Script | Qué hace |
|---|---|
| `01-Diagnostico-Disco.ps1` | Muestra qué carpetas ocupan más espacio y cuáles son caché (solo mira) |
| `02-Limpiar-Caches.ps1` | Limpia temporales y cachés que se regeneran solos |
| `03-Mover-Verificado.ps1` | Mueve una carpeta a otro disco y verifica la copia antes de borrar el original |
| `04-No-Suspender.ps1` | Que la PC no se suspenda ni hiberne sola (con `-Restaurar` para volver atrás) |
| `05-OneDrive-Solo-Nube.ps1` | Deja los archivos de OneDrive solo en la nube para liberar disco |
| `06-Chequeo-Salud.ps1` | Discos, espacio, memoria, batería y programas de inicio en un minuto (solo mira) |

**Uso:** clic derecho en el script > *Ejecutar con PowerShell*. Si Windows lo bloquea:
`powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\06-Chequeo-Salud.ps1`

La guía completa está en `producto/Guia - Automatiza tu PC con IA.pdf`.

**Probado en:** Windows 11 con PowerShell 5.1 (13/12/2026).

## Licencia

© 2026 elandxdd007. Todos los derechos reservados. El código está publicado para que se pueda ver; para usarlo en un producto, consultá antes.
