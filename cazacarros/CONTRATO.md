# CONTRATO entre las piezas de cazacarros (lo escribe el Supervisor; nadie lo cambia sin avisar)

Paquete `cazacarros/`. Python 3.14. Todo en español (nombres, mensajes). Dinero en dólares (float), distancias en millas.

## 1. Modelos — `cazacarros/modelos.py` (dueño: Cris 2)
```python
@dataclass
class Anuncio:
    fuente: str                 # "marketcheck", "ebay", "manual", ...
    id_fuente: str              # id dentro de la fuente (manual: hash del texto/url)
    url: str | None
    titulo: str                 # título del anuncio tal cual
    texto: str                  # descripción completa tal cual
    precio: float | None
    anio: int | None
    marca: str | None           # normalizada: "Honda", "Toyota", ...
    modelo: str | None          # normalizado: "Civic"
    version: str | None         # "EX", "LX"...
    millaje: int | None
    transmision: str | None     # "manual" | "automatica" | None
    carroceria: str | None      # "sedan" | "cupe" | "hatchback" | "pickup" | "suv" | "van" | "otro" | None
    vin: str | None
    zip: str | None
    distancia_millas: float | None
    dias_publicado: int | None
    fotos: list[str] = field(default_factory=list)
    vendedor: str | None = None          # "particular" | "dealer" | None
    estado_titulo: str | None = None     # "limpio" | "salvage" | "rebuilt" | "bonded" | "sin_titulo" | None
    es_subasta: bool = False
    fecha_visto: str = ""                # ISO 8601
    datos_extra: dict = field(default_factory=dict)  # lo que devolvió la fuente, por si sirve

    @property
    def clave(self) -> str: ...          # f"{fuente}:{id_fuente}"

@dataclass
class Evaluacion:
    clave: str
    descartado: bool
    motivos_descarte: list[str]
    senales_positivas: list[str]
    senales_riesgo: list[str]
    fallas_detectadas: list[str]         # claves de la tabla de fallas
    reparacion_estimada: float
    valor_reventa: float | None
    n_comparables: int
    costos: dict[str, float]             # {"impuesto": .., "titulo_registro": .., "tarifas_subasta": ..}
    ganancia: float | None
    puntaje: int                         # 0..100
    desglose_puntaje: dict[str, float]
    oferta_sugerida: float | None
    explicacion: str                     # 3 o 4 líneas en español
    checklist: list[str]                 # qué revisar en persona
    recalls: list[dict] = field(default_factory=list)
    vin_decodificado: dict = field(default_factory=dict)
```

## 2. Config — `cazacarros/config.py` (dueño: Cris 2)
`cargar_config(ruta: str | None = None) -> dict` lee `config.toml` si existe, si no `config.ejemplo.toml`, y completa con defaults.
Claves mínimas: `zip`, `radio_millas`, `precio_max`, `reparacion_max`, `ganancia_min`, `carrocerias` (lista),
`descartar_motor_transmision` (bool), `impuesto_tx` (0.0625), `titulo_registro` (USD), `tarifas_subasta` (tabla o
fórmula), `pesos_puntaje` (dict), `puntaje_alerta_min`, rutas `db` y `tabla_fallas`.
Secretos SOLO por variables de entorno (o `.env` en la carpeta, ignorado por git): `MARKETCHECK_API_KEY`,
`EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET`, `DISCORD_WEBHOOK_URL`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
`cargar_secretos() -> dict` los lee; nunca se imprimen ni se guardan en la base.

## 3. Conectores — `cazacarros/fuentes/` (dueño: Cris 3)
```python
class Fuente(Protocol):
    nombre: str
    def disponible(self, secretos: dict) -> tuple[bool, str]: ...        # (False, "falta MARKETCHECK_API_KEY")
    def buscar(self, config: dict, secretos: dict) -> list[Anuncio]: ...
```
- `fuentes/marketcheck.py`, `fuentes/ebay.py`: implementan Fuente.
- `fuentes/manual.py`: `desde_texto(texto: str, url: str | None = None) -> Anuncio` (extrae lo que pueda del texto pegado).
- `fuentes/nhtsa.py`: `decodificar_vin(vin) -> dict`, `recalls(marca, modelo, anio) -> list[dict]`, `quejas(marca, modelo, anio) -> list[dict]`.
- `fuentes/__init__.py`: `todas() -> list[Fuente]`.
- `fuentes/comparables.py`: `comparables(anuncio, config, secretos) -> list[float]` (precios de anuncios parecidos en la zona; usa Marketcheck si hay clave; si no, los guardados en la base).
Red: urllib con timeout, reintento corto, User-Agent honesto ("cazacarros/0.1 uso personal"), respetar límites. En las pruebas NADA sale a internet: fixtures en `tests/fixtures/`.

## 4. Núcleo — `cazacarros/` (dueño: Cris 2)
- `normalizar.py`: `normalizar(a: Anuncio) -> Anuncio` (marca/modelo/transmisión/carrocería/estado de título desde texto).
- `duplicados.py`: `deduplicar(anuncios) -> list[Anuncio]` (por VIN; si no, año+marca+modelo+millaje parecido+precio).
- `reglas.py`: `descartes(a, config) -> list[str]`, `senales(a) -> tuple[list[str], list[str]]` (positivas, riesgo). Texto en inglés y español.
- `reparaciones.py` + `datos/fallas.csv` (editable: clave, patrones, costo_piezas, horas, dificultad, grave): `detectar_fallas(texto) -> list[dict]`, `estimar(fallas) -> float`.
- `valor.py`: `valor_reventa(precios_comparables) -> tuple[float|None, int]` (mediana, n).
- `ganancia.py`: `calcular(valor, precio, reparacion, config, es_subasta) -> tuple[float, dict]`. Fórmula: ganancia = valor - precio - reparación - impuesto TX (6.25 % del precio) - título y registro - tarifas de subasta.
- `puntaje.py`: `puntuar(...) -> tuple[int, dict]` (ganancia, precio vs mercado, facilidad de reparación, riesgo, distancia).
- `explicacion.py`: `explicar(a, ev) -> str`, `checklist(a, ev) -> list[str]`, `oferta(a, ev, config) -> float`.
- `evaluar.py`: `evaluar(a: Anuncio, config, secretos, base=None, enriquecer=True) -> Evaluacion` (une todo; con VIN llama a nhtsa si enriquecer).
- `db.py`: SQLite. `Base(ruta)`: `guardar_anuncio(a)` (y anota precio en historial si cambió), `guardar_evaluacion(ev)`, `historial_precios(clave)`, `listar(orden="puntaje", filtros={})`, `registrar_transaccion(clave, tipo, monto, fecha, notas)` (compra/venta/reparación real), `transacciones()`.

## 5. Salidas — `cazacarros/salidas/` (dueño: Cris 4)
- `alertas.py`: `enviar(anuncio, ev, secretos, dry_run=False) -> list[str]` (Discord webhook y/o Telegram; sin secretos = no manda y lo dice).
- `panel/servidor.py` + `panel/pagina.html`: http.server en 127.0.0.1:8766; lista por puntaje, filtros, detalle con historial de precios, checklist, formulario de modo manual (pegar texto/enlace) y de compras/ventas.
- `cli.py` / `__main__.py`: `python -m cazacarros buscar | evaluar-texto | panel | registrar | fuentes`.
- `iniciar.cmd`: crea .venv si falta y abre el panel. Ejecutable local opcional con PyInstaller en `dist/` (NO se sube).

## 6. Investigación — `docs/FUENTES.md` (dueño: Cris 1)
Por fuente: API oficial sí/no, costo, límites, si los términos permiten acceso automatizado, licencia de dealer/broker
(subastas), tarifas; con link a la fuente oficial. Valores de Texas (impuesto, título, registro) con fuente.

## Reglas de convivencia
- Cada Cris toca SOLO sus archivos. Si necesita algo de otro, usa la firma de arriba (o un stub temporal en su prueba).
- Pruebas: `tests/test_<modulo>.py`, `python -m unittest`, sin red.
- Nada de borrar archivos ajenos. Nada de git: el Supervisor hace los commits.