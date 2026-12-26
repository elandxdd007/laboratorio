"""
Recolección de datos de salud de la PC.

Solo LEE: no cambia nada del sistema. Usa psutil (licencia BSD-3) y, si hay una
placa NVIDIA, la herramienta nvidia-smi que viene con el driver.
"""
from __future__ import annotations

import datetime as _dt
import shutil
import subprocess
import time

import psutil

# Umbrales para avisos: (atención, crítico)
UMBRALES = {
    "cpu": (80, 95),          # % de uso
    "ram": (85, 95),          # % de uso
    "disco": (85, 95),        # % de uso
    "gpu_temp": (80, 90),     # °C
    "bateria_baja": (20, 10), # % de carga (al revés: menos es peor)
}


def nivel(valor: float | None, clave: str) -> str:
    """Devuelve 'ok', 'atencion' o 'critico' según el umbral de esa métrica."""
    if valor is None:
        return "sin_datos"
    atencion, critico = UMBRALES[clave]
    if clave == "bateria_baja":
        if valor <= critico:
            return "critico"
        return "atencion" if valor <= atencion else "ok"
    if valor >= critico:
        return "critico"
    return "atencion" if valor >= atencion else "ok"


def bytes_legibles(n: float) -> str:
    """1536 -> '1,5 KB'. Usa coma decimal."""
    unidades = ["B", "KB", "MB", "GB", "TB"]
    n = float(n)
    for u in unidades:
        if abs(n) < 1024 or u == unidades[-1]:
            texto = f"{n:.1f}" if u != "B" else f"{n:.0f}"
            return f"{texto.replace('.', ',')} {u}"
        n /= 1024
    return f"{n} B"


def duracion_legible(segundos: float) -> str:
    """93784 -> '1 d 2 h 3 min'."""
    s = int(segundos)
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m = s // 60
    partes = []
    if d:
        partes.append(f"{d} d")
    if h or d:
        partes.append(f"{h} h")
    partes.append(f"{m} min")
    return " ".join(partes)


def leer_gpu_nvidia(salida: str | None = None) -> list[dict]:
    """Lee las placas NVIDIA con nvidia-smi. Si no hay, devuelve []

    `salida` permite probar el análisis sin tener la placa.
    """
    if salida is None:
        exe = shutil.which("nvidia-smi")
        if not exe:
            return []
        try:
            r = subprocess.run(
                [exe, "--query-gpu=name,temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=4,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            salida = r.stdout
        except Exception:
            return []

    def num(x):
        try:
            return float(x.strip())
        except (ValueError, AttributeError):
            return None

    placas = []
    for linea in salida.strip().splitlines():
        campos = [c.strip() for c in linea.split(",")]
        if len(campos) < 5:
            continue
        nombre, temp, uso, mem_usada, mem_total = campos[:5]
        potencia = campos[5] if len(campos) > 5 else ""
        placas.append({
            "nombre": nombre,
            "temp_c": num(temp),
            "uso_pct": num(uso),
            "vram_usada_mb": num(mem_usada),
            "vram_total_mb": num(mem_total),
            "potencia_w": num(potencia),
        })
    return placas


class Recolector:
    """Toma una foto del estado de la PC. Guarda la muestra anterior para calcular velocidades de red y disco."""

    def __init__(self):
        self._red_anterior = psutil.net_io_counters()
        self._disco_anterior = psutil.disk_io_counters()
        self._t_anterior = time.monotonic()
        psutil.cpu_percent(None)  # la primera lectura de CPU siempre da 0: se descarta

    def _velocidades(self) -> dict:
        ahora = time.monotonic()
        dt = max(ahora - self._t_anterior, 0.001)
        red = psutil.net_io_counters()
        disco = psutil.disk_io_counters()
        v = {
            "red_bajada_bps": (red.bytes_recv - self._red_anterior.bytes_recv) / dt,
            "red_subida_bps": (red.bytes_sent - self._red_anterior.bytes_sent) / dt,
            "disco_lectura_bps": ((disco.read_bytes - self._disco_anterior.read_bytes) / dt) if disco and self._disco_anterior else None,
            "disco_escritura_bps": ((disco.write_bytes - self._disco_anterior.write_bytes) / dt) if disco and self._disco_anterior else None,
        }
        self._red_anterior, self._disco_anterior, self._t_anterior = red, disco, ahora
        return v

    def recolectar(self, top_procesos: int = 8) -> dict:
        cpu_pct = psutil.cpu_percent(None)
        frec = psutil.cpu_freq()
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()

        discos = []
        for p in psutil.disk_partitions(all=False):
            if "cdrom" in p.opts or not p.fstype:
                continue
            try:
                u = psutil.disk_usage(p.mountpoint)
            except (PermissionError, OSError):
                continue
            if u.total < 1024 ** 3:  # se ignoran unidades de menos de 1 GB (montajes internos del sistema)
                continue
            discos.append({
                "unidad": p.mountpoint, "sistema": p.fstype,
                "total": u.total, "usado": u.used, "libre": u.free, "pct": u.percent,
                "nivel": nivel(u.percent, "disco"),
            })

        procesos = []
        for pr in psutil.process_iter(["name", "memory_info"]):
            try:
                rss = pr.info["memory_info"].rss if pr.info["memory_info"] else 0
                procesos.append((pr.info["name"] or "?", rss))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        agrupados: dict[str, int] = {}
        for nombre, rss in procesos:
            agrupados[nombre] = agrupados.get(nombre, 0) + rss
        top = sorted(agrupados.items(), key=lambda x: x[1], reverse=True)[:top_procesos]

        bat = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
        bateria = None
        if bat is not None:
            bateria = {"pct": bat.percent, "enchufada": bat.power_plugged,
                       "nivel": "ok" if bat.power_plugged else nivel(bat.percent, "bateria_baja")}

        gpus = leer_gpu_nvidia()
        for g in gpus:
            g["nivel"] = nivel(g["temp_c"], "gpu_temp")

        arranque = psutil.boot_time()
        datos = {
            "momento": _dt.datetime.now().isoformat(timespec="seconds"),
            "cpu": {"pct": cpu_pct, "nucleos": psutil.cpu_count(logical=True),
                    "mhz": round(frec.current) if frec else None, "nivel": nivel(cpu_pct, "cpu")},
            "ram": {"total": mem.total, "usada": mem.used, "disponible": mem.available, "pct": mem.percent,
                    "nivel": nivel(mem.percent, "ram")},
            "swap": {"total": swap.total, "usada": swap.used, "pct": swap.percent},
            "discos": discos,
            "gpus": gpus,
            "bateria": bateria,
            "procesos": [{"nombre": n, "ram": r} for n, r in top],
            "encendida_seg": time.time() - arranque,
            "velocidades": self._velocidades(),
        }
        datos["avisos"] = avisos(datos)
        return datos


def avisos(d: dict) -> list[dict]:
    """Lista de avisos para mostrar arriba del panel, del más grave al menos grave."""
    out = []
    if d["cpu"]["nivel"] in ("atencion", "critico"):
        out.append({"nivel": d["cpu"]["nivel"], "texto": f"Procesador al {d['cpu']['pct']:.0f}%"})
    if d["ram"]["nivel"] in ("atencion", "critico"):
        out.append({"nivel": d["ram"]["nivel"], "texto": f"Memoria RAM al {d['ram']['pct']:.0f}%"})
    for disco in d["discos"]:
        if disco["nivel"] in ("atencion", "critico"):
            out.append({"nivel": disco["nivel"],
                        "texto": f"Disco {disco['unidad']} al {disco['pct']:.0f}% ({bytes_legibles(disco['libre'])} libres)"})
    for g in d["gpus"]:
        if g["nivel"] in ("atencion", "critico"):
            out.append({"nivel": g["nivel"], "texto": f"Placa de video a {g['temp_c']:.0f} °C"})
    b = d.get("bateria")
    if b and b["nivel"] in ("atencion", "critico"):
        out.append({"nivel": b["nivel"], "texto": f"Batería al {b['pct']:.0f}% y desenchufada"})
    if d["encendida_seg"] > 14 * 86400:
        out.append({"nivel": "atencion", "texto": f"Encendida hace {duracion_legible(d['encendida_seg'])}: conviene reiniciar"})
    orden = {"critico": 0, "atencion": 1}
    return sorted(out, key=lambda a: orden.get(a["nivel"], 2))
