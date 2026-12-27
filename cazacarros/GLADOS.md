# GLaDOS — verificación de cazacarros

GLaDOS es la tester del equipo. Prueba, documenta cada falla con algo que la reproduzca y no toca el código. Los arreglos los
hacen los Cris (Cris 1 documentación, Cris 2 núcleo, Cris 3 fuentes, Cris 4 salidas, panel y `.exe`).

## Veredicto final: ✅ se puede publicar

Fueron 2 vueltas. En la **vuelta 1** (2026-12-27, 00:25) encontré 7 fallas graves (🟠) y 20 menores (🟡), ninguna que rompa el
programa (🔴). En la **vuelta 2** (2026-12-27, 01:11) las 7 graves están arregladas y comprobadas otra vez. De las 20 menores
quedan 2, que son cosméticas, y un punto que la documentación deja abierto a propósito (M19). Nada de eso frena la publicación.

Lo que sigue abierto:
- 🟡 **M16**: ruff marca 1 aviso, `salidas/filas.py:127`, un `zip()` sin `strict=` (B905). → Cris 4.
- 🟡 **M21 (nueva)**: la explicación y la tarjeta redondean distinto cuando la ganancia termina en ,50. La captura del README
  dice "~$2,504" en el texto y "$2,505" en el recuadro. Python redondea al par (`f"{x:,.0f}"`) y JavaScript, hacia arriba.
  → Cris 2 / Cris 4.
- 🟡 **M19**: la licencia para comprar en Copart o IAA en Texas sigue "sin confirmar" en `docs/FUENTES.md`, pero está bien
  marcado y la §10 lo deja en la lista de cosas que el usuario tiene que revisar a mano. Es honesto, no es un error.

## Vuelta 2: qué corrí

| Qué | Resultado |
|---|---|
| `python -m unittest discover -s tests` | **260 pruebas, OK** |
| `pytest --cov=cazacarros` | 260 passed, 63 subtests · **cobertura total 92 %** (la más baja: `cli` y `flujo`, 83 %) |
| `ruff` (E9, F, B) | 1 aviso (M16) |
| `bandit -r cazacarros` | Solo avisos esperables: B608 (nombres de columna fijos), B110/B112 (seguir aunque falle una fuente), B310 (URL validada), B105 (falso positivo). Ya no aparece el sha1 |
| Mis 13 scripts de la vuelta 1, otra vez | Todo lo que había fallado ahora da lo esperado (tabla de abajo) |
| `terminos_marketcheck_e2e.py` (nuevo) | Búsqueda completa de Marketcheck con la red simulada y alertas simuladas. Revisé **todas** las tablas de la base: **0 restos de texto del vendedor y 0 precios**. `alertas_enviadas` guarda solo clave, fecha y canal |
| Modo manual por la consola | Comparables a mano, valor a mano, Copart por enlace, `--subasta copart --puja`, archivo con BOM, config con BOM y config rota: todo bien |
| Modo manual por el panel (`panel_manual_v2.py`) | 5/5: comparables, valor, Copart por enlace, casilla "Es subasta" con IAA y puja, y las tarifas de subasta aparecen en el detalle. Si los comparables no tienen sentido, el aviso es claro ("cada precio tiene que estar entre $100 y $200,000"). El único "error" de la consola del navegador es ese 400, provocado a propósito |
| Panel completo (`panel_playwright.py`) | **32/32**, 0 errores de JavaScript |
| `.exe` nuevo en una carpeta temporal | Es de 01:08 y ningún archivo fuente es más nuevo. `fuentes`, `demo` (21), `evaluar-texto` con Copart y comparables, `panel` + `/api/resumen` y `limpiar-demo --si` funcionan. Cerré los 2 procesos que abre el `.exe` y quedaron **0 vivos** |
| Privacidad (76 archivos que se publicarían) | **0** apariciones de nombre del usuario, del código postal o la ciudad reales, rutas de usuario de Windows, emails o nombres de trabajo. El zip de ejemplo es 77001 y `docs/panel.png` muestra 77001 |
| Secretos en las pruebas | Todos son falsos a la vista (`webhooks/0/FALSO`, `clave-de-prueba-xyz`). No tienen forma de secreto real, así que la protección de GitHub no debería frenar el push |
| `.gitignore` | Deja fuera `config.toml`, `.env`, `*.db`, `dist/`, `build/`, `.venv`, `_logs` y ahora también `_glados/` |

Todo se corrió contra bases temporales que ya borré. La base real del usuario no se tocó, no se mandó ninguna alerta real y
no se consultaron Marketcheck ni eBay.

## Vuelta 2: estado de cada falla

| # | Falla de la vuelta 1 | Vuelta 2 | Evidencia |
|---|---|---|---|
| G1 | Sin tope con pocos comparables (99 puntos y alerta con 1 comparable) | ✅ | Con 1 o 2 comparables: 69 puntos y sin alerta; con 3: 99 (`ataque_topes.py`) |
| G2 | Los comparables de la base ignoraban el millaje | ✅ | Un carro de 265k millas ya no usa los de 60k: sin valor, 28 puntos (`ataque_millaje.py`) |
| G3 | Con la regla de motor y caja apagada, la falla desaparecía | ✅ | Ahora es "Falla grave": reparación de $625 o $912, se descarta por pasar el máximo (`motor_toggle.py`) |
| G4 | Marketcheck gastaba 102 llamadas por búsqueda | ✅ | 3 llamadas para 100 anuncios del mismo modelo, con un tope de 10 por búsqueda; FUENTES.md corregido (`cuota_marketcheck.py`) |
| G5 | De Marketcheck quedaban texto y precio guardados | ✅ | 0 restos en todas las tablas (`terminos_marketcheck.py` y `_e2e.py`) |
| G6 | Una subasta pegada a mano no se trataba como subasta | ✅ | Los enlaces de copart.com e iaai.com se reconocen y cobran $408 de tarifa; casilla en el panel; `--subasta` y `--puja` en la consola |
| G7 | Sin Marketcheck no había valor de mercado | ✅ | `--comparables` o `--valor` en la consola y campos en el panel; el README explica el límite |
| M1 | El README decía 219 pruebas | ✅ | Dice 260; también coinciden 16 de alertas, 29 del panel y 17 de la consola |
| M2 | "selling for my uncle, title in his name" no se descartaba | ✅ | 0 de 35 casos distintos de lo esperado (`ataque_textos.py`) |
| M3 | No leía precios como "OBO 1800", "1800$" o "1500 dollars" | ✅ | Los lee; "$1" ahora se descarta por precio no creíble |
| M4 | No leía millajes como "200k+" o "99k" | ✅ | 200000 y 99000 |
| M5 | Una subasta de eBay pagaba la tarifa de Copart | ✅ | Tarifa $0 |
| M6 | La regla de precio absurdo descartaba subastas | ✅ | Ya no descarta |
| M7 | Una config con BOM o mal escrita hacía caer el programa | ✅ | La de BOM se lee bien; la rota da un mensaje en español con la línea que falla |
| M8 | Un archivo con BOM dejaba `\ufeff` en el título | ✅ | El título sale limpio |
| M9 | El `.exe` estaba viejo | ✅ | Rearmado después del último cambio |
| M10 | "Sin fotos" contaba como algo bueno en cada anuncio manual | ✅ | Ya no aparece |
| M11 | La explicación decía "Mazda Mazda3" | ✅ | Dice "Mazda3" |
| M12 | Faltaba leer una captura de pantalla | ✅ | Queda para la v2 y así lo dicen el README y FUENTES.md |
| M13 | El registro de compras y ventas no ajustaba la fórmula | ✅ | El README explica que es de la fase 3 y que por ahora se ajusta a mano |
| M14 | `_glados/` no estaba ignorada por git; las pruebas tenían secretos con forma real | ✅ | Está ignorada; los secretos de las pruebas se ven falsos |
| M15 | `.gitignore` tenía un comentario de otro proyecto | ✅ | Corregido |
| M16 | ruff: 5 avisos | 🟡 | Queda 1 (B905 en `filas.py:127`) |
| M17 | sha1 sin `usedforsecurity=False` | ✅ | bandit ya no lo marca |
| M18 | Nombres personales en el código y los docs | ✅ | 0 apariciones en lo que se publica |
| M19 | Licencia de subastas en Texas sin confirmar | 🟡 | Sigue sin confirmar, pero está marcado y en la lista de revisión a mano |
| M20 | Las fechas sin zona horaria se tomaban como UTC | ✅ | Ahora se toman como hora local (`db._a_fecha_hora`) |

## Pedido original → estado final

| Punto | Estado |
|---|---|
| Parámetros configurables (zip, radio de 50 mi, $2,500, $600, $800, solo sedán, cupé y hatchback) | ✅ (zip de ejemplo 77001; el real va en `config.toml`, que no se sube) |
| Señales que suben el puntaje (funciona, carrocería sana, interior sucio, falla barata, título a nombre del vendedor, modelo fácil, manual, vendedor motivado, fotos malas) | ✅ |
| Descartes (título salvage, rebuilt, bonded o sin título, agua, daño estructural, airbags, motor o caja con regla que se puede apagar, vendedor que no es dueño, estafa) | ✅ |
| Fuentes: solo APIs oficiales, el resto en modo manual (texto y enlace; la captura queda para la v2) | ✅ |
| Subastas: tarifas y riesgo; licencia en Texas sin confirmar | ✅ / 🟡 M19 |
| Normalizar, duplicados, VIN y recalls de NHTSA (probado en vivo en la vuelta 1) | ✅ |
| Valor de reventa: mediana de comparables (marca, modelo, año ±2, millaje ±40.000) o cargados a mano | ✅ |
| Reparación con tabla editable y fórmula de ganancia (6,25 %, regla del 80 %, título y registro, subasta) | ✅ (3 cuentas a mano iguales al centavo) |
| Puntaje de 0 a 100 con topes (50 sin la ganancia mínima, 69 con pocos comparables) | ✅ |
| Explicación de 3 o 4 líneas, lista de inspección y oferta | ✅ |
| Alertas Discord/Telegram (foto, precio, ganancia, enlace, explicación) sin filtrar secretos | ✅ |
| Panel con filtros, historial de precios, compras y ventas, aviso de Texas en la 3.ª y 4.ª venta | ✅ |

## Vuelta 1 (resumen)

223 pruebas OK y 91 % de cobertura. Las 7 graves de esa vuelta:
- **G1.** Sin tope con pocos comparables: un solo comparable daba 99 puntos y alerta.
- **G2.** Los comparables de la base no filtraban por millaje.
- **G3.** Con la regla de motor y caja apagada, la falla desaparecía.
- **G4.** Una búsqueda gastaba 102 llamadas de Marketcheck.
- **G5.** De Marketcheck quedaban guardados pedazos del texto del vendedor y el precio.
- **G6.** Copart e IAA pegados a mano no se trataban como subasta.
- **G7.** Sin Marketcheck no había valor de mercado.

Las 20 menores eran de lectura de precio y millaje, BOM, el `.exe` viejo, la documentación y la privacidad. El detalle está en
la tabla de la vuelta 2.

## ¿Original?

Sí. Ningún otro proyecto del Laboratorio busca reventas por ganancia neta. Este descuenta el impuesto y la ley de Texas y la
reparación con tus propias manos, y no se limita a comparar precios.

## Scripts

Están en `_glados/`, que **está ignorada por git** y no se publica:
- `ataque_textos.py`, `ataque_nucleo.py`, `ataque_topes.py`, `ataque_millaje.py`, `motor_toggle.py` y `carrocerias.py`
- `nhtsa_vivo.py`: este sí sale a internet, a NHTSA.
- `preparar_base.py`, `panel_playwright.py`, `panel_manual_v2.py`
- `alertas_mock.py`, `terminos_marketcheck.py`, `terminos_marketcheck_e2e.py`, `cuota_marketcheck.py` y `debug_vencido.py`
