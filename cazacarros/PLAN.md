# cazacarros — buscador de carros usados para comprar, arreglar y revender

Proyecto grande de fin de semana (2026-12-26). Uso personal.

## Objetivo
Encontrar carros baratos cerca de un código postal, evaluarlos como oportunidad de compra, arreglo y reventa,
y avisar de los mejores, con una explicación en español de por qué sí o no, qué revisar y cuánto ofrecer.

## Qué tiene de distinto
Los buscadores de autos ordenan por precio o por "buen trato" contra el mercado. cazacarros ordena por **ganancia
neta de revender** después de arreglarlo con mano de obra propia: descuenta reparación estimada (tabla editable de
fallas y piezas), impuesto de Texas, título y registro y tarifas de subasta; premia lo que espanta a otros compradores
(carro sucio, fotos malas, vendedor apurado) y descarta lo riesgoso (salvage, inundación, estafas).

## Parámetros por defecto (config.ejemplo.toml; la config real va en config.toml, que NO se sube)
Código postal de ejemplo 77001 (Houston), radio 50 millas, compra máx. $2,500, reparación máx. $600, ganancia mín. $800,
solo sedán, cupé y hatchback.

## Reglas
- Solo APIs oficiales o accesos permitidos por los términos. Nada de saltar logins, captchas ni bloqueos.
- Sitios sin automatización permitida: modo manual (el usuario pega el enlace o el texto) y se evalúa igual.
- Claves de API y webhooks solo en variables de entorno / .env (ignorado por git). El código nunca las imprime.
- Python 3.14, biblioteca estándar siempre que se pueda (urllib, sqlite3, http.server, tomllib).

## Equipo y reparto (sábado 2026-12-26 a la noche)
- Cris 1 — Fuentes: investigación con fuentes de cada sitio (API, costo, límites, términos) + tarifas de Texas -> docs/FUENTES.md y valores de config.
- Cris 2 — Núcleo: modelos, config, normalización, duplicados, descartes y señales, reparación, valor, ganancia, puntaje, explicación, base de datos.
- Cris 3 — Conectores: NHTSA (VIN, recalls, quejas), Marketcheck, eBay, modo manual.
- Cris 4 — Salidas: alertas Discord/Telegram, panel web, CLI, lanzador iniciar.cmd y ejecutable local.
- GLaDOS verifica al final. El Supervisor integra y publica.

## Fases
1. Una o dos fuentes con API, puntaje y alertas.
2. Modo manual y panel web.
3. Subastas, historial de precios y ajuste con compras y ventas reales.