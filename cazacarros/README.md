# cazacarros

Buscador de carros usados para **comprar barato, arreglar con tus manos y revender**. Busca cerca de un código postal,
evalúa cada carro como negocio (cuánto vale, cuánto cuesta arreglarlo, cuánto te queda), te avisa de los mejores por
Discord o Telegram y te muestra todo en un panel en tu navegador. Uso personal, todo en español, pensado para Windows.

![Panel de cazacarros con los anuncios ficticios de la demo](docs/panel.png)

*El panel con los anuncios ficticios de la demo (no son carros reales).*

## Qué tiene de distinto

Los buscadores de autos ordenan por precio o por "buen trato" contra el mercado. cazacarros ordena por **ganancia neta
de revender** después de arreglarlo con mano de obra propia:

- Descuenta la **reparación estimada** (tabla editable de fallas y piezas), el **impuesto de Texas (6.25 %)**, título y
  registro y las tarifas de subasta.
- **Premia** lo que espanta a otros compradores: carro sucio, fotos malas, vendedor apurado ("must sell", "OBO", precio
  rebajado, muchos días publicado), transmisión manual.
- **Descarta** lo riesgoso: título salvage/rebuilt/bonded o sin título, inundación o agua, daño estructural, airbags
  desplegados, motor o transmisión rotos (se puede apagar), vendedor que no es el dueño y señales de estafa (precio
  absurdo, pide depósito, no deja ver el carro). También lo que no es sedán, cupé o hatchback.
- Para cada carro escribe **3 o 4 líneas en español**: por qué sí o por qué no, qué revisar en persona y cuánto ofrecer.
- Lleva un **registro de tus compras y ventas reales** para comparar la ganancia real con la estimada. (Todavía no
  ajusta la fórmula solo: eso es de la fase 3. Por ahora te muestra la diferencia para que ajustes la config a mano.)

## Cómo se usa

1. Tené Python 3 instalado (python.org). Probado con Python 3.14 en Windows 11.
2. Doble clic en **`iniciar.cmd`**. La primera vez crea un entorno en `.venv` (la app no necesita paquetes externos) y,
   si la base está vacía, carga **anuncios ficticios de demostración** para que veas el panel con datos sin tener
   ninguna clave. Después abre el navegador en `http://127.0.0.1:8766/`.
3. Para cerrarlo, cerrá la ventana negra.

### Desde la consola

| Comando | Qué hace |
|---|---|
| `python -m cazacarros` | Lo mismo que `iniciar.cmd`: demo si la base está vacía y abre el panel |
| `python -m cazacarros fuentes` | Qué fuentes y alertas están listas y qué clave falta (nunca muestra las claves) |
| `python -m cazacarros buscar` | Busca en las fuentes con API, normaliza, saca duplicados, evalúa, guarda y avisa las que pasan el umbral. Con clave de Marketcheck, al final dice cuántas llamadas gastó |
| `python -m cazacarros buscar --dry-run` | Igual, pero **no manda** alertas: muestra qué mandaría |
| `python -m cazacarros evaluar-texto anuncio.txt` | Evalúa un anuncio copiado (o pegalo directo: sin archivo lee lo que escribas) |
| `python -m cazacarros evaluar-texto anuncio.txt --comparables "3500,4200,3900"` | Igual, con precios de carros parecidos que viste (o `--valor 4000` para un valor de mercado a mano) |
| `python -m cazacarros evaluar-texto anuncio.txt --subasta copart --puja 1200` | Es una subasta (`copart`, `iaa`, `gobierno` u `otra`): cobra sus tarifas y usa la puja actual como precio |
| `python -m cazacarros panel [--puerto 8766] [--no-abrir]` | Solo el panel |
| `python -m cazacarros registrar compra demo:demo-01 1900` | Registra una `compra`, `reparacion`, `otro` gasto o `venta` real (`--fecha`, `--notas`) |
| `python -m cazacarros registrar --lista` | Tus compras y ventas, con ganancia real vs estimada |
| `python -m cazacarros demo` | Carga los anuncios ficticios de demostración |
| `python -m cazacarros limpiar-demo` | Borra los anuncios de demo: dice cuántos son y pide confirmación (`--si` para no preguntar). Tus compras y ventas no se tocan |

`buscar`, `evaluar-texto` y `panel` aceptan `--sin-nhtsa` para no consultar VIN ni recalls.

### Ejecutable (.exe)

`construir_exe.cmd` arma `dist\cazacarros.exe` con [PyInstaller](https://pyinstaller.org), que se instala **solo**
dentro del `.venv` de esta carpeta. Doble clic en el `.exe` hace lo mismo que `iniciar.cmd`. Tu `config.toml`, tu `.env`
y la base `cazacarros.db` van en la misma carpeta que el `.exe`. El `.exe` no se sube al repositorio.

Probado con PyInstaller 6.22.3 y Python 3.14.6 en Windows 11, copiado a una carpeta aparte: el `.exe` (unos 10 MB)
muestra las fuentes, carga la demo, evalúa un anuncio desde un archivo con `--comparables`, sirve el panel, borra la
demo con `limpiar-demo --si`, crea la base al lado del ejecutable y, con un `config.toml` mal escrito, dice en español
qué línea falla. Sus anuncios de demo son 21 (los ejemplos de `tests/fixtures` no van adentro del `.exe`; con
`iniciar.cmd` son 26).

## El panel

- **Oportunidades:** tarjetas ordenadas por puntaje con foto, precio, ganancia estimada, oferta sugerida, explicación,
  motivos de descarte y de riesgo, recalls y el desglose del puntaje. Filtros: puntaje mínimo, precio máximo, ganancia
  mínima, fuente, ocultar descartados, solo transmisión manual y mostrar vencidos. El botón **Quitar datos de demo**
  borra los anuncios ficticios (pide confirmación).
- **Detalle:** las cuentas paso a paso, el **historial de precios** del anuncio (gráfico), la **lista de inspección en
  persona** (se puede imprimir sola), recalls de NHTSA y el VIN decodificado. Aviso: la API pública de recalls es por
  modelo y año, no por VIN; los recalls abiertos de un VIN se confirman en <https://www.nhtsa.gov/recalls>.
- Los anuncios de **eBay** de más de 6 horas no se muestran por defecto (filtro "mostrar vencidos") y avisan "dato de
  eBay de más de 6 h: refrescá con buscar". Los de **Marketcheck** muestran solo nuestra evaluación y el enlace (ver
  [Términos de las fuentes](#términos-de-las-fuentes)).
- **Modo manual:** pegás el texto (y si querés el enlace) de un anuncio de Craigslist, OfferUp, Facebook Marketplace o una
  subasta, y se evalúa igual que los demás. cazacarros **no abre** esos enlaces: solo lee lo que pegaste.
  - Casilla **Es subasta** con el tipo (Copart, IAA, gobierno u otra) y la puja actual: así se cobran las tarifas de
    subasta y la puja pasa a ser el precio.
  - Campos para **precios de carros parecidos que viste** o un **valor de mercado a mano** (ver
    [Valor de mercado](#valor-de-mercado-y-comparables)).
  - Leer una **captura de pantalla** todavía no está (queda para la v2): por ahora copiá y pegá el texto.
- **Compras y ventas:** registrás compra, reparación, otros gastos y venta de cada carro, y ves la ganancia real contra la
  que había estimado cazacarros.
- **Aviso de la ley de Texas:** con la 3.ª venta del año aparece un aviso amarillo y desde la 4.ª uno rojo (en el panel
  y al usar `registrar venta`). Ver [Límite de ventas por año](#límite-de-ventas-por-año-texas).

## Configuración

- **`config.toml`** (no se sube a git): copiá `config.ejemplo.toml` y cambiá lo que quieras. El ejemplo trae el código
  postal 77001 (Houston, TX): poné el tuyo en `config.toml`. Además: radio 50 millas, compra máxima $2,500,
  reparación máxima $600, ganancia mínima $800, solo sedán, cupé y hatchback, y el puntaje mínimo para mandar una
  alerta.
- **`.env`** (no se sube a git) con las claves, una por línea. Ninguna es obligatoria: sin claves funcionan el modo
  manual, la demo y el panel.

```
MARKETCHECK_API_KEY=
EBAY_CLIENT_ID=
EBAY_CLIENT_SECRET=
DISCORD_WEBHOOK_URL=
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
```

## Fuentes

Solo APIs oficiales o accesos que los términos permiten; nada de saltar logins, captchas ni bloqueos. El detalle (costo,
límites, términos, con enlaces a las páginas oficiales) está en [docs/FUENTES.md](docs/FUENTES.md).

| Fuente | Cómo entra |
|---|---|
| Marketcheck (agregador de anuncios) | API con `MARKETCHECK_API_KEY` (plan gratis: 500 llamadas por mes) |
| eBay Motors | API Browse con `EBAY_CLIENT_ID` y `EBAY_CLIENT_SECRET` |
| NHTSA (VIN, recalls, quejas) | API pública y gratis, sin clave |
| Craigslist, OfferUp, Facebook Marketplace | **Modo manual**: sus términos no permiten programas automáticos |
| Copart, IAA, subastas de gobierno | **Modo manual** |

## Términos de las fuentes

Qué guarda cazacarros de cada fuente y por qué (detalle y enlaces en [docs/FUENTES.md](docs/FUENTES.md)):

| Fuente | Qué se guarda | Por qué |
|---|---|---|
| Marketcheck | En la tabla de anuncios: **solo clave, fuente, id, enlace y fecha** (sin texto, fotos, precio ni historial de precios). En la de evaluaciones: nuestro resultado (puntaje, valor de reventa, reparación, impuesto, ganancia estimada, oferta, explicación y señales), **sin el precio pedido ni citas del texto del vendedor**. En el registro de alertas: **solo clave y fecha** | Sus términos (§7.1) prohíben guardar sus respuestas más allá de cada consulta |
| eBay | El anuncio, pero **vence a las 6 horas**: el panel lo oculta y `buscar` borra lo vencido antes de buscar de nuevo | Sus términos piden que los datos de un anuncio que se muestran no tengan más de 6 horas (§8.1(c)) |
| Modo manual (Craigslist, OfferUp, Facebook, subastas) | Todo lo que pegaste | Es tu propio texto; cazacarros no abre esos sitios |
| NHTSA | Lo que sirve para la evaluación (VIN decodificado, recalls) | Datos públicos del gobierno de EE. UU. |
| Demo | Todo, con la fuente "demo" | Son inventados; no se usan como comparables de precio para anuncios reales y se borran con `limpiar-demo` |

Como valor de mercado solo cuentan anuncios guardados que sirven de comparables: sin Marketcheck guardado, sin eBay
vencido, sin títulos malos ni descartados por riesgo, y sin la demo.

## Límite de ventas por año (Texas)

En Texas, vender **5 o más autos en un año sin licencia de dealer (GDN) es ilegal**
([Transportation Code §503.024](https://texas.public.law/statutes/tex._transp._code_section_503.024)). Máximo 4 por
año calendario, y cada auto tiene que estar **titulado a tu nombre** antes de venderlo. cazacarros cuenta las ventas
que registrás (carros distintos por año) y avisa en amarillo con la 3.ª y en rojo desde la 4.ª.

## Ganancia y puntaje (resumen)

```
ganancia = valor_reventa − precio − reparación − impuesto TX (6.25 %) − título y registro − tarifas de subasta
```

- **Impuesto de Texas:** 6.25 % del precio; en ventas entre particulares Texas lo cobra sobre el mayor entre el precio
  y el 80 % del valor de mercado, y cazacarros lo calcula así por defecto (`usar_valor_presuntivo` en la config).

- **Valor de reventa:** mediana de los precios de anuncios parecidos en la zona: misma marca y modelo, año ±2 y, si el
  anuncio dice el millaje, millaje ±40.000 millas (`anios_comparables` y `margen_millaje_comparables` en la config).
- **Reparación:** según las fallas que menciona el anuncio, con una tabla editable de fallas y costo de piezas.
- **Puntaje de 0 a 100:** combina ganancia, precio contra el mercado, facilidad de reparación, riesgo y distancia.
- **Tarifas de subasta: SIN CONFIRMAR.** Copart e IAA no publican su tabla de forma legible; la config usa un supuesto
  prudente (15 % del precio más cargos fijos, ver `[tarifas_subasta]` en `config.ejemplo.toml`). Revisalo antes de
  pujar.

## Valor de mercado y comparables

Sin valor de mercado no hay ganancia, y sin ganancia no hay negocio. Con **menos de 3 comparables** (precios de carros
parecidos: misma marca y modelo, año ±2 y millaje ±40.000 millas) el valor es poco confiable: **el puntaje no pasa de 69 y no se
manda alerta** (el umbral de alerta es 70). Ver `comparables_min` y `tope_puntaje_pocos_comparables` en la config.

De dónde salen los comparables:

1. **Marketcheck** (con `MARKETCHECK_API_KEY`): pide anuncios parecidos en la zona en cada evaluación.
2. **Tu base**: anuncios guardados que sirven de comparables. Sin Marketcheck tarda en juntarse, porque las búsquedas
   traen sobre todo carros baratos y lo de eBay vence a las 6 horas.
3. **A mano, en el modo manual**: si viste carros parecidos en venta, cargá sus precios.
   - En el panel: campo "Precios de carros parecidos que viste" (por ejemplo `3500, 4200, 3900`) o "Valor de mercado a
     mano".
   - En la consola: `evaluar-texto anuncio.txt --comparables "3500,4200,3900"` o `--valor 4000`.
   - Esos precios reemplazan a los de la base para ese anuncio. Un valor a mano cuenta como **un** comparable más: solo
     con él, el puntaje sigue con tope 69.

## Alertas

Discord (webhook, con foto, precio, ganancia, puntaje, oferta, enlace y explicación) y/o Telegram (bot). Solo se avisa
de los carros que no están descartados y pasan el puntaje y la ganancia mínimos. **El mismo anuncio no se vuelve a
avisar, salvo que baje de precio** (los de Marketcheck no se reavisan: de ellos solo se anota la clave y la fecha). Sin claves no se manda nada y lo dice. Las claves nunca se imprimen ni se guardan en
la base.

## Seguridad

- El panel escucha solo en `127.0.0.1` (únicamente tu PC) y rechaza pedidos que lleguen con otro nombre de host.
- La página arma todo con `textContent` (nunca mete el texto de un anuncio como HTML) y tiene una política de contenido
  que solo permite su propio script.
- Los formularios se validan en el servidor y el tamaño de lo que se manda está limitado (64 KB).
- Las alertas solo salen hacia un webhook de Discord o la API de Telegram, y los mensajes de error tapan las claves.

## Cómo se probó

- `python -m unittest discover -s tests`: **260 pruebas, todas pasan**, sin internet (las fuentes y la red están
  simuladas). De las salidas: 16 de alertas (Discord y Telegram con la red simulada, anti-spam, que de Marketcheck solo
  se anote clave y fecha, que las claves no aparezcan en mensajes ni en el registro), 29 del panel (levanta el servidor
  en un puerto libre: rutas, filtros, vencidos, modo manual con subasta y comparables, compras y ventas, aviso de Texas
  en la 3.ª y 4.ª venta, quitar la demo con confirmación, cuerpo demasiado grande, otro host, que la página no use
  `innerHTML`) y 17 de la consola (archivo con BOM, config mal escrita, informe de Marketcheck al final de `buscar`, y
  una prueba con el núcleo real: carga la demo en una base temporal, la sirve el panel, evalúa una subasta con
  comparables a mano, registra compras y ventas y quita la demo).
- A mano en Windows 11 con Python 3.14.6: `iniciar.cmd` en una copia limpia de la carpeta (crea el `.venv` solo),
  `fuentes`, `demo`, `buscar --dry-run` sin claves, `evaluar-texto` con un anuncio en español, `registrar`,
  `registrar --lista` y `limpiar-demo` (con y sin confirmar).
- El panel se recorrió con un navegador real (Microsoft Edge sin ventana, manejado con Playwright): lista, filtros,
  detalle con gráfico y checklist, un anuncio de eBay vencido, uno de Marketcheck, el aviso de ventas, modo manual
  (con una subasta y comparables cargados a mano), compras y ventas y el botón de quitar la demo, **sin errores de JavaScript**. De ahí sale `docs/panel.png`.
- No se probó con claves reales: **no se mandó ninguna alerta de verdad** ni se consultaron Marketcheck o eBay.

## Limitaciones

- Son **estimaciones**: revisá el carro en persona (la lista de inspección ayuda) antes de pagar.
- El valor de reventa depende de tener comparables. Sin `MARKETCHECK_API_KEY` usa los anuncios guardados en tu base, que
  al principio son pocos.
- De Marketcheck no queda historial de precios ni texto (sus términos no lo permiten), y lo de eBay dura 6 horas.
- Las tarifas de subasta están **sin confirmar** (supuesto del 15 %).
- eBay pide aprobación para usar su API de compras en producción.
- Craigslist, OfferUp, Facebook Marketplace y las subastas van por modo manual.
- Los anuncios de la demo son inventados y quedan en tu base con la fuente "demo" hasta que los quitás (botón del
  panel o `limpiar-demo`).
- Las alertas y las fuentes con API todavía no se probaron con claves reales.

## Créditos y licencias

- [NHTSA](https://www.nhtsa.gov) — APIs públicas de vPIC (decodificador de VIN), recalls y quejas.
- [Marketcheck](https://www.marketcheck.com) y [eBay](https://developer.ebay.com) — APIs usadas bajo sus propios términos.
- [PyInstaller](https://pyinstaller.org) (GPL v2 con excepción para el ejecutable) — solo como herramienta para armar el
  `.exe`; no forma parte de la app.
- [Playwright](https://playwright.dev) (Apache-2.0) — solo como herramienta para sacar la captura del panel.
- Código de esta carpeta: © 2026 elandxdd007 (ver la licencia abajo).

## Licencia

© 2026 elandxdd007. Todos los derechos reservados, salvo el código de terceros, que mantiene su propia licencia.
El código está publicado para que se pueda ver; para usarlo en un producto, consultá antes.
