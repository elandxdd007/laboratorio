# FUENTES de cazacarros: qué se puede usar, cuánto cuesta y qué permiten los términos

Investigación de Cris 1. **Fecha de lectura: 2026-12-27** (todas las páginas se leyeron ese día; cuando el lector de páginas
entregó una copia guardada con otra fecha, va anotada como "copia del AAAA-MM-DD").
Regla: lo que no se pudo confirmar en una página oficial dice **"sin confirmar"**. Nada de esto es asesoría legal ni fiscal.

---

## 0. Resumen en una tabla

| Fuente | ¿API oficial? | Costo | ¿Automatización permitida? | Recomendación |
|---|---|---|---|---|
| **Marketcheck** (agregador) | Sí (REST, `api_key` en la URL) | Gratis: 500 llamadas/mes (≈ 50 búsquedas de hasta 10 llamadas → 1–2 por día), 5 por segundo, radio máx. 100 mi. Básico $299/mes + tarifas por llamada | Sí, con su API. **Prohíbe guardar respuestas** más allá de una petición | **API (fase 1)**, pero sin guardar historial de sus datos (ver §1.1) |
| **Auto.dev** (agregador, alternativa 1) | Sí (REST, `Authorization: Bearer`) | Gratis: 1.000 llamadas/mes, 5 por segundo | Sí, con su API (sus términos de caché: sin revisar) | **API de respaldo**. Solo trae anuncios de **dealers** |
| **VinAudit** Market Listings (alternativa 2) | Sí | Solo "Enterprise", precio a consultar | Con contrato | No usar por ahora |
| **eBay Motors** (Browse API) | Sí | Gratis; 5.000 llamadas/día por defecto | Sí con API; eBay dice que el uso en producción de las Buy APIs es "para partners" | **API (fase 1) si eBay aprueba la clave de producción**; si no, modo manual |
| **Craigslist** | No hay API pública | — | **No**: prohíbe robots/scrapers, con multas fijadas | **Modo manual** |
| **OfferUp** | No hay API pública | — | **No**: prohíbe cualquier medio automatizado | **Modo manual** |
| **Facebook Marketplace** | No para leer anuncios (solo para publicar, socios) | — | **No** sin permiso escrito de Meta | **Modo manual** |
| **Copart** | No hay API pública de búsqueda para compradores (sin confirmar) | Tarifas de comprador (ver §4) | El sitio bloquea bots | **Modo manual**; casi todo es salvage → se descarta igual |
| **IAA (IAAI)** | No hay API pública (sin confirmar) | Tarifas no leíbles (sitio bloquea lectores) | El sitio bloquea bots | **Modo manual** |
| **Subastas de gobierno** (Public Surplus, GovDeals, HPD, Harris County) | No | Prima del comprador 0–15 % según vendedor | Sin API; términos no revisados | **Modo manual** |
| **NHTSA vPIC** (VIN) | Sí, gratis, sin clave | $0 | Sí (control automático de tráfico) | **API (fase 1)** |
| **NHTSA Recalls / Quejas** | Sí, gratis | $0 | Sí | **API (fase 1)** por marca/modelo/año |
| **KBB / Edmunds / J.D. Power / Black Book** | Solo para empresas | Contrato (J.D. Power: desde $945 por 1.000 consultas) | — | **No usar**: valor = mediana de comparables |

---

## 1. Agregadores de anuncios con API

### 1.1 Marketcheck — RECOMENDADO para fase 1 (con una condición)

- **API oficial:** sí. Base `https://api.marketcheck.com`. La clave va como parámetro `api_key` en la URL (nunca en cabecera).
  Ejemplo oficial: `GET https://api.marketcheck.com/v2/search/car/active?api_key=...&make=Toyota&zip=30301&radius=50`.
  Fuente: <https://developers.marketcheck.com/llms.txt>
- **Endpoints útiles** (fuente: <https://docs.marketcheck.com/docs/api/cars>, copia del 2026-12-26):
  - Anuncios activos (dealers): `/v2/search/car/active`
  - Anuncios de particulares (FSBO): `/v2/search/car/fsbo/active` — usa los mismos filtros que la búsqueda de inventario. **No dice de qué
    sitios saca los anuncios de particulares** (los ejemplos nombran autotrader.com, cars.com, listedbuy.com; Craigslist/Facebook/OfferUp:
    sin confirmar). Fuente: <https://developers.marketcheck.com/apis/private-party-search>
  - Precio estimado: `/v2/predict/car/us/marketcheck_price` (pide `vin`, `miles`, `dealer_type` = franchise|independent, y `zip`);
    con comparables: `/v2/predict/car/us/marketcheck_price/comparables/decode` (devuelve mediana y percentiles).
    Ojo: estima precio de **dealer**, no de venta entre particulares. Fuente: <https://developers.marketcheck.com/apis/marketcheck-price>
  - Decodificar VIN: `/v2/decode/car/{vin}/specs`; historial del anuncio por VIN: `/v2/history/car/{vin}`.
  - Subastas: existe "Auction Inventory Search API" ($0.008 por llamada en planes pagos).
- **Costo y límites** (fuente: <https://developers.marketcheck.com/pricing.json>, precios revisados por Marketcheck el 2026-11-17;
  y <https://docs.marketcheck.com/docs/get-started/api/quota-and-rate-limits>, copia del 2026-12-26):

  | Plan | Precio | Llamadas/mes | Por segundo | Radio máx. |
  |---|---|---|---|---|
  | Free | $0 | 500 (se corta al llegar) | 5 | 100 mi |
  | Basic | $299/mes + tarifas | 5.000 | 5 | 100 mi |
  | Standard | $749/mes + tarifas | sin tope (pago por uso) | 40 | 500 mi |

  Tarifas por llamada (Basic/Standard): búsqueda de inventario $0.002; búsqueda de particulares $0.01; MarketCheck Price $0.07;
  VIN básico $0.0015; historial por VIN $0.006. El plan Free "no tiene cargos por llamada"; **qué endpoints incluye el Free: sin confirmar**
  (solo dice que no incluye APIs de terceros).
- **Términos** (fuente: <https://developers.marketcheck.com/terms>, "Last updated Oct 20, 2026"):
  - Licencia para "aplicaciones de uso interno ... que operas tú mismo" → uso personal: OK.
  - **§7.1: prohíbe guardar en caché las respuestas más allá de lo necesario para una sola petición.** No se pueden armar copias,
    espejos ni **archivos históricos** (§3.2, §5.1.4).
  - Prohíbe scraping y crear varias cuentas para esquivar el límite gratis (§1.4, §5.1.10). Pide mayor de 18, nombre real y
    **correo de empresa** (§1.2).
- **Cuenta:** registro en <https://developers.marketcheck.com/sign-up> → la clave sale en el panel. Variable: `MARKETCHECK_API_KEY`.
- **Recomendación para cazacarros:** usarla en fase 1 para **buscar** y para **comparables**, pero:
  1. **Cuenta de llamadas:** una búsqueda no es una sola llamada. Suma las páginas de resultados y los comparables por modelo.
      Cris 3 guarda en caché los comparables de cada modelo mientras dura la búsqueda y pone un tope
      `marketcheck_max_llamadas` (10 por búsqueda por defecto). Con 500 llamadas/mes y hasta 10 por búsqueda alcanza para
      **≈ 50 búsquedas al mes, o sea 1–2 por día**. **Recomendación: 1 búsqueda automática por día** (≈ 30 al mes ≈ 300
      llamadas), que deja ~200 llamadas de margen para búsquedas a mano y comparables del modo manual. Subir a 2 por día solo si
      el gasto real por búsqueda queda en 8 llamadas o menos. En el plan Free, al llegar a 500 la API se corta hasta el mes siguiente.
  2. **Conflicto con el contrato:** el historial de precios y los comparables "guardados en la base" chocan con §7.1. Propuesta:
     guardar en SQLite solo lo que el sistema **calcula** (puntaje, evaluación, la decisión) y la clave del anuncio; o guardar solo
     anuncios de fuentes propias (modo manual). El Supervisor decide.

### 1.2 Auto.dev — alternativa 1 (respaldo gratis)

- **API oficial:** sí. `GET https://api.auto.dev/listings`, cabecera `Authorization: Bearer <clave>`.
  Filtros: `zip` + `distance` (millas, 50 por defecto), `retailListing.price` (ej. `<2500`), `vehicle.bodyStyle` (`sedan,coupe`),
  `vehicle.transmission` (`manual`), `retailListing.miles`, `vehicle.year/make/model`, paginación `page`/`limit` (máx. 500).
  Fuente: <https://docs.auto.dev/v2/reference/searchVehicleListings>
- **Solo dealers** ("U.S. physical & online dealers"); no documenta filtro de particulares.
- **Costo:** Free $0 con 1.000 llamadas/mes (se corta al llegar), 5 por segundo; Growth $299/mes ($0.0015 por llamada de anuncios).
  Fuente: <https://www.auto.dev/pricing>
- **Términos sobre guardar datos:** sin revisar → **sin confirmar**.
- **Recomendación:** conector de respaldo y segunda fuente de comparables. Los dealers casi nunca tienen autos de < $2.500, así
  que el rendimiento esperado es bajo.

### 1.3 VinAudit Market Listings — alternativa 2

- API de anuncios activos de dealers y marketplaces (EE. UU./Canadá), con filtro por zip, radio y **tipo de vendedor**, estadísticas
  de precio, días publicado e historial de precio. **Precio: solo "Enterprise", a consultar**; prueba gratis: no se menciona.
  Fuente: <https://data.vinaudit.com/market-listings-api>
- **Recomendación:** no usar por ahora (sin precio público).

---

## 2. eBay Motors — Browse API

- **Endpoint:** `GET https://api.ebay.com/buy/browse/v1/item_summary/search`. Token de aplicación con **client credentials**,
  scope `https://api.ebay.com/oauth/api_scope`. Fuente:
  <https://developer.ebay.com/api-docs/buy/browse/resources/item_summary/methods/search>
  (El token se pide a `https://api.ebay.com/identity/v1/oauth2/token`: endpoint estándar de OAuth de eBay, **no releído en esta sesión**.)
- **Categoría:** Cars & Trucks = **6001**; en EE. UU. los vehículos solo se publican en eBay Motors (site 100).
  Fuente: <https://developer.ebay.com/api-docs/user-guides/static/trading-user-guide/ebay-motors-categories.html>
  Si Browse devuelve autos de eBay Motors con `category_ids=6001` (y qué `X-EBAY-C-MARKETPLACE-ID` usar): **sin confirmar**, probar
  en sandbox/producción.
- **Filtros por ubicación:** recogida local con los **cuatro** filtros juntos: `pickupPostalCode`, `pickupCountry`, `pickupRadius`,
  `pickupRadiusUnit` (obligatorios los cuatro). Precio: `price:[..2500]` + `priceCurrency:USD`. `buyingOptions` por defecto solo trae
  FIXED_PRICE: pedir `{AUCTION|FIXED_PRICE|BEST_OFFER|CLASSIFIED_AD}`. Una categoría por consulta. `limit` máx. 200,
  `offset` máx. 9.999 (10.000 resultados por búsqueda). Fuentes: página del método (arriba) y
  <https://developer.ebay.com/api-docs/buy/ref-buy-browse-filters.html>
- **Límite:** 5.000 llamadas/día (todos los métodos de Browse menos getItems); se puede subir con el "Application Growth Check".
  Fuente: <https://developer.ebay.com/develop/api/buy/api_call_limits>
- **Acceso a producción (ojo):** eBay dice "The use of eBay's Buy APIs in production is intended for eBay partners only" y que
  muchas son "Limited Release", sin decir si Browse lo es. Sandbox: abierto a cualquiera con cuenta de desarrollador.
  Fuentes: <https://www.developer.ebay.com/api-docs/buy/buy-requirements.html>,
  <https://developer.ebay.com/api-docs/buy/browse/basics/overview.html>. **Si una cuenta personal nueva obtiene Browse en
  producción: sin confirmar.**
- **Términos** (API License Agreement, <https://developer.ebay.com/develop/api-license-agreement>, fecha visible "Sept 3, 2025"):
  los datos de un anuncio mostrados no pueden tener más de **6 horas** de antigüedad (§8.1(c)); borrar el contenido cuando ya no
  esté público (§8.1(b)(1)); copias intermedias se borran cuando ya no hacen falta (§3.1(b)).
- **Cuenta:** cuenta gratis en el eBay Developers Program → crear keyset → `EBAY_CLIENT_ID` y `EBAY_CLIENT_SECRET`.
- **Recomendación:** **API en fase 1** si la clave de producción funciona; refrescar o borrar anuncios con más de 6 h. Si eBay
  no da acceso a producción → modo manual (pegar el enlace).

---

## 3. Clasificados sin API: Craigslist, OfferUp, Facebook Marketplace → MODO MANUAL

| Sitio | Qué dicen los términos | Fuente |
|---|---|---|
| Craigslist | Prohíbe "copy/collect CL content via robots, spiders, scripts, scrapers, crawlers" y equivalentes manuales. Multas fijadas: $3.000 por día por copiar contenido sin permiso; $0.25 por página pasadas las 1.000 páginas en 24 h. Habla de una API, pero solo con acuerdo escrito aparte. Términos "last updated August 16, 2019". RSS: no lo menciona (sin confirmar). | <https://www.craigslist.org/about/terms.of.use.html> |
| OfferUp | §7: prohíbe "Use any type of automated means ... to collect or extract data from OfferUp" (bots, robots, spiders, scripts, crawlers, scrapers) y apps de terceros sin consentimiento escrito. Sin API pública. Términos actualizados el 21-dic-2026. | <https://offerup.com/terms> |
| Facebook Marketplace | "Platform APIs are the only allowable means to access data programmatically, unless you have our prior written permission"; Términos 3.2.3 prohíben recolectar datos por medios automatizados. Las APIs de Marketplace (Product Item, Seller) son para **socios que publican**, no para leer anuncios. | <https://developers.facebook.com/docs/development/terms-and-policies/automated-data-collection/>, <https://developers.facebook.com/docs/marketplace/partnerships/> |

**Recomendación:** modo manual. El usuario abre el anuncio con su navegador, copia el **texto o el enlace** y lo pega en el panel
(en la v1 **no** se aceptan capturas de pantalla: queda para una versión futura);
`fuentes/manual.py` lo evalúa igual que los demás. Nada de scrapers, extensiones que recolecten solas ni servicios de terceros de
"scraping" (Apify y similares): van contra los términos de estos sitios.

---

## 4. Subastas

### 4.1 Copart

- **API pública para compradores:** no encontré ninguna (**sin confirmar**). Las páginas de copart.com se cargan con JavaScript y el
  servidor bloquea lectores automáticos (respuesta de 212 bytes) → **no automatizar**.
- **Tarifas** (fuente: <https://help.copart.com/22724/kb/article/120718>, copia sin fecha; hoy esa ayuda redirige a
  <https://www.copart.com/help/categories>):
  - Tarifa de comprador: **porcentaje del precio final**, distinto para comprador sin licencia que para dealer. **Tabla por rango:
    sin confirmar** (no se pudo leer en una página oficial).
  - Virtual bid fee (pujar por internet): según el precio, "never more than **$149**".
  - Gate fee: **$79** por compra. Ambiental: **$10**. Pago en persona: +$20. Pago tarde (más de 3 días hábiles): $50.
  - Título: $20 recogido; envío $20 FedEx / $15 USPS. Re-subasta si no paga en 8 días: 10 % (mínimo $600). Almacenaje: según sede.
- **Licencia en Texas:** qué títulos puede comprar el público sin licencia en Texas y si necesita broker: **sin confirmar** (las páginas
  de licencias por estado no se pudieron leer).
- **SIN CONFIRMAR para Texas:** (a) la tabla de porcentaje de comprador por rango de precio, (b) si el público sin licencia puede
  comprar en Texas autos con título limpio o solo salvage, (c) si hace falta broker y cuánto cobra. Hasta confirmarlo, cazacarros usa
  los fijos confirmados + un 15 % **supuesto** (ver `valores_texas.toml`).
- **Recomendación:** modo manual. La mayoría es salvage, que cazacarros descarta.

### 4.2 IAA (iaai.com)

- **API pública:** no encontré (**sin confirmar**). El sitio usa protección anti-bots (Incapsula) en las páginas de tarifas.
- **Quién compra:** cada estado pone sus reglas. Una cuenta pública solo ve el inventario "available to the public", y en algunos estados
  hace falta un **broker**. Texas: la página no lo dice. Fuente: <https://www.iaai.com/us/Articles/online-car-auctions-who-can-buy>
- **Tarifas:** IAA tiene cuatro tablas ("Standard IAA Non-Licensed Buyer Fees", etc.) enlazadas desde
  <https://www.iaai.com/us/Marketing/buyer-fees>. **Montos: sin confirmar** (la página de la tabla devuelve bloqueo anti-bots).
- **SIN CONFIRMAR para Texas:** todas las tarifas (porcentaje, internet/live bid, servicio, ambiental, título) y qué puede comprar
  el público sin licencia en Texas (título limpio / salvage / broker). cazacarros usa un 15 % **supuesto**.
- **Recomendación:** modo manual; usar la calculadora oficial al pujar y cargar las tarifas a mano.

### 4.3 Subastas públicas y de gobierno (zona de Houston: condados Harris, Fort Bend y Waller)

| Subasta | Cómo funciona | ¿Licencia? | Tarifas | Fuente |
|---|---|---|---|---|
| **Policía de Houston (HPD)**: vehículos abandonados | Subastas diarias desde las 8:00 en los depósitos; también lista "solo en línea" en Public Surplus. Contado, "as is", solo se mira por fuera. Entregan un **Auction Sales Receipt** que se lleva a la oficina de impuestos del condado para sacar el título. | Abierta al público. **Quien compre 5 o más vehículos en un año calendario necesita licencia MVD** y no lo dejan pujar sin ella. Los salvage, solo para dealers de salvage. | No dice | <https://www.houstontx.gov/police/auto-dealers-detail/vehicle-auction> |
| **Ciudad de Houston** (excedentes) | Subastas en línea vía houstoncitysurplus.org → publicsurplus.com | Abierta al público | No dice | <https://www.houstontx.gov/ara/operations/asset_disposition.html> |
| **Condado de Harris** | Casi todos los vehículos los subasta **Houston Auto Auction** (empresa externa) | Sin confirmar | Sin confirmar | <https://purchasing.harriscountytx.gov/Services/Public-Surplus-Auction> |
| **Estado de Texas (TFC/TxDOT)** | En línea vía **Public Surplus**, más una tienda en Austin. El público compra después de 10 días hábiles. | Público OK | TxDOT: "all sales are subject to a purchaser fee" (monto no dado) | <https://web.tfc.texas.gov/public/state-surplus-store>, <https://www.txdot.gov/business/surplus-and-salvage-of-state-property.html> |
| **Public Surplus** | Cada agencia decide; "our fee can be passed on to the buyers" | — | Variable, sin porcentaje publicado | <https://register.publicsurplus.com/sms/about/agencyfaq.ftlh> |
| **GovDeals** | Contrato tipo (Maine, 2022): tarifa máxima **12,5 %** cobrada al comprador como prima; el vendedor puede absorberla | — | 0–12,5 % (de un contrato de 2022; tarifa en Texas: sin confirmar) | [Contrato de precios GovDeals (maine.gov)](https://www.maine.gov/dafs/bbm/procurementservices/sites/maine.gov.dafs.bbm.procurementservices/files/inline-files/2022%20Price%20Schedule%201662487279_GovDeals%20-%20Price%20Catalog.pdf) |
| **PropertyRoom** (subastas policiales) | Prima del comprador de **10 %, 12 % o 15 %** en autos (se ve en cada lote) | — | 10–15 % | <https://help.propertyroom.com/support/solutions/articles/44001805140-buyer-s-premium> |

**Recomendación:** modo manual. Con autos de gobierno, sumar la prima del lote y el impuesto. Ver §6.3: comprar en subasta de gobierno
de Texas no usa la regla del SPV.

---

## 5. NHTSA (gratis) — API en fase 1

- **Decodificar VIN (vPIC):** `https://vpic.nhtsa.dot.gov/api/vehicles/decodevinvalues/{VIN}?format=json&modelyear={AÑO}`.
  Lote: `/vehicles/DecodeVINValuesBatch/` (POST, formato `vin,año;vin,año`, **máx. 50 VIN**). La página no menciona ninguna clave.
  Límite: "controlled by an automated traffic rate control mechanism" (sin número); para uso masivo ofrecen descargar la base.
  Fuente: <https://vpic.nhtsa.dot.gov/api/> (copia del 2026-12-26)
- **Recalls por vehículo:** `https://api.nhtsa.gov/recalls/recallsByVehicle?make={MARCA}&model={MODELO}&modelYear={AÑO}`
- **Recall por campaña:** `https://api.nhtsa.gov/recalls/campaignNumber?campaignNumber={N}`
- **Quejas:** `https://api.nhtsa.gov/complaints/complaintsByVehicle?make={MARCA}&model={MODELO}&modelYear={AÑO}`
- **Ratings:** `https://api.nhtsa.gov/SafetyRatings/modelyear/{AÑO}/make/{MARCA}/model/{MODELO}`
  Fuente: <https://www.nhtsa.gov/node/102181> (copia del 2026-12-26). La página no menciona ninguna clave ni límite numérico.
- **Ojo:** la API da los recalls del **modelo**, no si ese **VIN** tiene recalls abiertos. La página de NHTSA no ofrece una API de
  recalls por VIN. En el texto, decir "recalls del modelo"; la consulta por VIN la hace el usuario en nhtsa.gov/recalls (checklist).
- **Recomendación:** API, sin clave, con caché local (son datos públicos del gobierno) y como máximo ~1 consulta por segundo
  (supuesto prudente, no es un límite publicado).

---

## 6. Texas: impuestos, título, registro y licencia de dealer (CLAVE)

### 6.1 Impuesto de venta de vehículo entre particulares (6,25 %) y el SPV

- Tasa: **6,25 %**. Fuentes: <https://hctax.net/Auto/UsedCar>, <https://www.txdmv.gov/motorists/buying-or-selling-a-vehicle>
- **Regla del SPV** (Standard Presumptive Value) — Comptroller, página modificada el 30-ene-2025:
  <https://comptroller.texas.gov/taxes/motor-vehicle/private-party-spv.php>
  - "Tax is calculated on the greater of the actual sales price or **80 percent of the SPV**."
  - Si pagas **80 % del SPV o más** → impuesto sobre el precio.
  - Si pagas **menos del 80 % del SPV** → impuesto sobre el 80 % del SPV, **salvo** que presentes un avalúo certificado
    (Formulario **14-128**) hecho **dentro de 30 días** por un dealer con licencia o un ajustador de seguros con licencia → impuesto sobre
    el valor del avalúo (nunca menor que el precio pagado). El avalúo de un dealer cuesta **$100–$300** (autos/camionetas ligeras), según
    hctax.net. Si ya pagaste sobre el SPV, puedes pedir reembolso con el formulario 14-202.
  - El SPV lo fija TxDMV con una guía regional de precios entre particulares y **no considera el estado del carro**. Se consulta en la
    calculadora de SPV del sitio de TxDMV.
  - **No aplica el SPV** a: compras a dealers, vehículos salvage, abandonados, ventas por gravamen de depósito o mecánico, autos
    clásicos, trueques parejos, regalos, y **vehículos vendidos por entidades de gobierno de Texas o de EE. UU.**
- **Qué significa para cazacarros:** un carro "barato porque está feo" suele valer menos del 80 % de su SPV → el impuesto real sale más alto
  que 6,25 % × precio. Ejemplo: precio $1.500, SPV $4.000 → impuesto sobre $3.200 = **$200** (no $94). No hay API pública de SPV
  (la calculadora es una página web), así que la propuesta es:
  `impuesto = 0.0625 × max(precio, 0.80 × valor_reventa_estimado)` con el valor de reventa como aproximación del SPV
  (**aproximación nuestra, no regla oficial**). Con `es_subasta_gobierno=True` → `0.0625 × precio`.
- **Plazo y multas:** pagar dentro de **30 días calendario** desde la compra. Multa del **5 %** del impuesto si pasa el día 30, y otro
  **5 %** (total **10 %**) si sigue sin pagar 30 días después; mínimo $1. Fuente:
  <https://comptroller.texas.gov/taxes/publications/96-254/penalty.php>

### 6.2 Título, registro e inspección (comprador en el condado de Harris)

- **Plazo para titular:** "Vehicles are required to be titled in the buyer's name within **30 days** from the date of sale."
  Fuente: <https://www.txdmv.gov/motorists/buying-or-selling-a-vehicle>
- **Multa por transferir tarde:** $25 desde el día 31, +$25 por cada 30 días más, **máximo $250**. Fuente (oficina de impuestos de Travis):
  <https://tax-office.traviscountytx.gov/vehicles/titles/titles-options/transfers/transfer-fees-penalties>
- **Solicitud de título:** **$33**. Fuente: <https://hctax.net/Auto/UsedCar>
- **Registro:** si la placa del carro está vigente, transferirla cuesta **$2.50** (hctax.net). Si está vencida, hay que registrar:
  - TxDMV: base **$50.75** para autos y camionetas ligeras; cuota local del condado de $0 a $31.50; procesamiento **$4.75**;
    "inspection replacement fee" **$7.50**; tarifa de emisiones **$2.75** (de una tabla que TxDMV llama "de demostración").
    Fuente: <https://www.txdmv.gov/motorists/register-your-vehicle>
  - Calculadora del condado de Harris: base **$64.25** para autos de 6.000 lb o menos, más **$4.75** de procesamiento, más la parte de
    inspección del estado (no incluida). Fuente: <https://hctax.net/Auto/FeeEstimator>
- **Inspección:** desde el **1-ene-2025** los vehículos no comerciales **ya no necesitan inspección de seguridad**. En los condados con
  control de emisiones (**Harris y Fort Bend** entre ellos) siguen necesitando una **prueba de emisiones** aprobada antes de registrar.
  Fuente: <https://www.txdmv.gov/motorists/register-your-vehicle>. El costo máximo en estación es **$18.50** según DPS, pero esa página es
  de 2020 → **sin confirmar para 2026**: <https://www.dps.texas.gov/node/378>
  (La zona de búsqueda toca los condados Harris, Fort Bend y Waller; si Waller exige emisiones: sin confirmar.)
- **Vendedor:** presentar la "Vehicle Transfer Notification" dentro de 30 días después de vender (protege de multas y peajes del
  comprador). Fuente: <https://www.txdmv.gov/motorists/buying-or-selling-a-vehicle>

### 6.3 ¿Cuántos carros puede vender el usuario al año sin licencia de dealer (GDN)?

- **Ley (Código de Transporte de Texas §503.024(a)(1)):** no necesita GDN quien "sells or offers to sell during a calendar year
  **fewer than five vehicles of the same type**" que estén "**owned and registered in that person's name**".
  Fuente: <https://texas.public.law/statutes/tex._transp._code_section_503.024> (copia del 2026-12-26; texto oficial en
  statutes.capitol.texas.gov, capítulo 503).
- **En la práctica: máximo 4 autos por año calendario**, y cada uno **titulado y registrado a su nombre** antes de venderlo
  (nada de "brincar el título", o sea revender con el título a nombre del dueño anterior). Al **quinto** ya necesita licencia de dealer (GDN).
- Confirmación de la Policía de Houston: quien compre **5 o más** vehículos en un año calendario necesita licencia MVD para pujar en sus
  subastas. Fuente: <https://www.houstontx.gov/police/auto-dealers-detail/vehicle-auction>
- Para los dealers con licencia, TxDMV pide vender al menos 5 vehículos por año calendario para seguir activos.
  Fuente: <https://www.txdmv.gov/dealers/starting-your-new-dealership>
- Licencia "Independent (GDN)": "Allows to buy, sell or exchange the type of used vehicle for which the GDN is issued".
  Costos y fianza: **sin confirmar** en esta investigación. Fuente: <https://www.txdmv.gov/dealers/licensing>
- **Para cazacarros:** el panel debería llevar la cuenta de **ventas del año calendario** (con el registro de compras y ventas) y avisar
  al llegar a 3 y bloquear o avisar fuerte en 4.

---

## 7. Valor de mercado por año, modelo y millaje

| Servicio | ¿API para uso personal? | Costo | Fuente |
|---|---|---|---|
| Edmunds | **No**: "no longer able to offer our Developer Open API"; solo socios estratégicos, dealers y anunciantes | — | <https://help.edmunds.com/hc/en-us/articles/4414038118679-Edmunds-Developer-API> |
| KBB (InfoDriver Web Service) | Solo B2B por formulario de contacto (pide compañía e inventario) | No publicado | <https://b2b.kbb.com/industry-solutions/info-driver-web-service-idws> |
| J.D. Power (antes NADA) | Web service para suscriptores; "Values Online" desde **$945 por 1.000 consultas** | Por teléfono | <https://jdpowervalues.com/node/136> |
| Black Book (EE. UU.) | B2B; no encontré API para particulares (**sin confirmar**) | — | — |
| MarketCheck Price | Sí (ver §1.1); $0.07 por llamada en planes pagos; en Free: sin confirmar. Estima precio de **dealer** | — | <https://developers.marketcheck.com/apis/marketcheck-price> |

**Conclusión:** ninguna guía de valor (KBB, Edmunds, J.D. Power, Black Book) tiene una API accesible y barata para uso personal. cazacarros
usa la **mediana de comparables** de la zona (Marketcheck/Auto.dev en el momento + anuncios del modo manual), como dice el contrato
(`valor.py`). Opcional: comparar contra MarketCheck Price cuando haya VIN, sabiendo que da precio de dealer (más alto que entre
particulares).

---

## 8. Cuentas y claves que tendría que sacar el usuario

| Cuenta | ¿Gratis? | Para qué | Variable de entorno |
|---|---|---|---|
| Marketcheck (developers.marketcheck.com) | Sí (500 llamadas/mes). Pide **correo de empresa** | Búsqueda + comparables | `MARKETCHECK_API_KEY` |
| eBay Developers Program | Sí | Browse API (si dan producción) | `EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET` |
| Auto.dev (opcional) | Sí (1.000 llamadas/mes) | Respaldo, solo dealers | (nueva; no está en el contrato) |
| Bot de Telegram (BotFather) o webhook de Discord | Sí | Alertas | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` / `DISCORD_WEBHOOK_URL` |
| NHTSA | No hace falta cuenta | VIN, recalls, quejas | — |
| Copart / IAA / Public Surplus / GovDeals | Registro gratis como comprador (Copart/IAA pueden cobrar membresía: sin confirmar) | Solo para pujar a mano | — |

---

## 9. Valores para config (por defecto)

También están en `docs/valores_texas.toml` con su fuente.

```toml
impuesto_tx = 0.0625
spv_fraccion_minima = 0.80          # impuesto sobre max(precio, 0.80*SPV) en ventas entre particulares
titulo = 33.00                      # hctax.net
registro_transferencia_vigente = 2.50
registro_completo_aprox = 76.50     # 64.25 + 4.75 + 7.50 (Harris); la parte de inspección está sin confirmar
emisiones_estacion_max = 18.50      # DPS (página de 2020, sin confirmar en 2026)
titulo_registro = 128.00            # por defecto, conservador: 33 + 76.50 + 18.50
ventas_max_sin_licencia_por_anio = 4    # menos de 5 por año calendario (Transp. Code 503.024)
plazo_titulo_dias = 30
```
Subastas: Copart fijos = $79 (gate) + $10 (ambiental) + hasta $149 (virtual bid) + $20 (título); el % de comprador está sin confirmar.
Gobierno: prima del 0–15 % según el lote (GovDeals hasta 12,5 %, PropertyRoom 10/12/15 %).

---

## 10. Qué tiene que revisar el usuario a mano (lista corta de lo "sin confirmar")

1. **Copart (Texas):** tabla de tarifa de comprador sin licencia por rango de precio; si el público puede comprar autos de título limpio
   en Texas o solo salvage; si hace falta broker y cuánto cobra. (Copart bloquea lectores automáticos; no se evadió.)
2. **IAA (Texas):** tabla "Standard IAA Non-Licensed Buyer Fees" (porcentaje + internet bid + servicio + ambiental + título) y las reglas
   de compra para el público en Texas (título limpio / salvage / broker).
3. Copiar esas tablas en `docs/valores_texas.toml` (`[tarifas_subasta.copart]` y `[tarifas_subasta.iaa]`), poner
   `rangos_confirmados = true` y quitar el 15 % supuesto.
4. **eBay:** si la cuenta de desarrollador recibe Browse API en producción y si `category_ids=6001` devuelve autos de eBay Motors.
5. **Marketcheck:** qué endpoints entran en el plan Free (búsqueda de particulares y MarketCheck Price) y de qué sitios salen los
   anuncios de particulares.
6. **Registro en el condado:** la parte estatal de inspección/emisiones que se cobra al registrar ($7.50 en la tabla de TxDMV) y el costo
   actual de la prueba de emisiones en estación ($18.50 es de una página de DPS de 2020); si el condado de Waller exige emisiones.
7. **Licencia GDN:** costo y fianza, por si algún año se pasan las 4 ventas.
8. **Términos de Auto.dev** sobre guardar datos (no se revisaron).
