<#
  06 - Chequeo de salud de la PC
  Kit "Automatiza tu PC con IA"

  Qué hace: revisa en un minuto discos, espacio libre, memoria, batería, qué programas
  arrancan con Windows y qué está consumiendo más memoria, y te dice qué mirar.
  Qué NO hace: no cambia nada. Solo mira y guarda un reporte.

  Uso:
    Clic derecho > "Ejecutar con PowerShell"
#>
param(
    [switch]$SinPausa
)
$ErrorActionPreference = "SilentlyContinue"

$lineas = New-Object System.Collections.Generic.List[string]
$alertas = New-Object System.Collections.Generic.List[string]
function Linea([string]$t, [string]$color = "Gray") { Write-Host $t -ForegroundColor $color; $lineas.Add($t) }

Linea ""
Linea "=== Chequeo de salud - $(Get-Date -Format 'yyyy-MM-dd HH:mm') ===" Cyan

# Sistema
$os = Get-CimInstance Win32_OperatingSystem
$arranque = $os.LastBootUpTime
$dias = [math]::Round(((Get-Date) - $arranque).TotalDays, 1)
Linea "Equipo: $env:COMPUTERNAME  |  $($os.Caption)  |  encendida hace $dias días"
if ($dias -gt 14) { $alertas.Add("La PC lleva $dias días sin reiniciarse. Reiniciar de vez en cuando ayuda con las actualizaciones.") }

# Memoria
$totalGB = [math]::Round($os.TotalVisibleMemorySize / 1MB, 1)
$libreGB = [math]::Round($os.FreePhysicalMemory / 1MB, 1)
$color = if ($libreGB -lt 1) { "Red" } elseif ($libreGB -lt 2) { "Yellow" } else { "Green" }
Linea "Memoria RAM: $libreGB GB libres de $totalGB GB" $color
if ($libreGB -lt 2) { $alertas.Add("Queda poca RAM libre ($libreGB GB). Cierra programas que no uses (ver la lista de abajo).") }

# Discos: espacio
Linea ""
Linea "Espacio en discos:" Cyan
Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Used -ne $null -and ($_.Used + $_.Free) -gt 0 } | ForEach-Object {
    $total = $_.Used + $_.Free
    $pct = [math]::Round($_.Used * 100 / $total)
    $c = if ($pct -ge 90) { "Red" } elseif ($pct -ge 80) { "Yellow" } else { "Green" }
    Linea ("  {0}:  {1}% usado  |  {2:N1} GB libres de {3:N0} GB" -f $_.Name, $pct, ($_.Free / 1GB), ($total / 1GB)) $c
    if ($pct -ge 90) { $alertas.Add("El disco $($_.Name): está al $pct%. Usa 01-Diagnostico-Disco y 02-Limpiar-Caches.") }
}

# Discos: salud física
Linea ""
Linea "Salud de los discos:" Cyan
$fisicos = Get-PhysicalDisk
if ($fisicos) {
    foreach ($d in $fisicos) {
        $c = if ($d.HealthStatus -eq "Healthy") { "Green" } else { "Red" }
        Linea ("  {0}  ({1}, {2:N0} GB): {3}" -f $d.FriendlyName, $d.MediaType, ($d.Size / 1GB), $d.HealthStatus) $c
        if ($d.HealthStatus -ne "Healthy") { $alertas.Add("El disco '$($d.FriendlyName)' no figura como sano ($($d.HealthStatus)). Haz un backup YA.") }
    }
} else { Linea "  (no se pudo leer; prueba abriendo PowerShell como administrador)" DarkGray }

# Batería
$bat = Get-CimInstance Win32_Battery
if ($bat) {
    Linea ""
    Linea "Batería: $($bat.EstimatedChargeRemaining)% de carga" Cyan
    $full = (Get-CimInstance -Namespace root\wmi -ClassName BatteryFullChargedCapacity).FullChargedCapacity
    $diseno = (Get-CimInstance -Namespace root\wmi -ClassName BatteryStaticData).DesignedCapacity
    if ($full -and $diseno) {
        $salud = [math]::Round($full * 100 / $diseno)
        $c = if ($salud -lt 40) { "Red" } elseif ($salud -lt 60) { "Yellow" } else { "Green" }
        Linea "  Salud de la batería: $salud% de su capacidad original" $c
        if ($salud -lt 60) { $alertas.Add("La batería está al $salud% de su capacidad original. Si se hincha o calienta, cámbiala.") }
    }
}

# Procesos que más memoria usan
Linea ""
Linea "Lo que más memoria está usando ahora:" Cyan
Get-Process | Group-Object ProcessName | ForEach-Object {
    [pscustomobject]@{ Programa = $_.Name; MB = [math]::Round(($_.Group | Measure-Object WorkingSet64 -Sum).Sum / 1MB) }
} | Sort-Object MB -Descending | Select-Object -First 8 | ForEach-Object { Linea ("  {0,-30} {1,6} MB" -f $_.Programa, $_.MB) }

# Programas que arrancan con Windows
$inicio = Get-CimInstance Win32_StartupCommand
Linea ""
Linea "Programas que arrancan con Windows: $(@($inicio).Count)" Cyan
$inicio | Select-Object -First 15 | ForEach-Object { Linea "  - $($_.Name)" }
if (@($inicio).Count -gt 12) { $alertas.Add("Arrancan $(@($inicio).Count) programas con Windows. Desactiva los que no uses en Administrador de tareas > Inicio.") }

# Resumen
Linea ""
if ($alertas.Count -eq 0) { Linea "Todo en orden. Nada urgente." Green }
else {
    Linea "Para mirar:" Yellow
    foreach ($a in $alertas) { Linea "  * $a" Yellow }
}

# Guardar reporte
$dir = Join-Path $PSScriptRoot "reportes"
try {
    New-Item -ItemType Directory -Path $dir -Force -ErrorAction Stop | Out-Null
    $archivo = Join-Path $dir "chequeo-salud-$(Get-Date -Format 'yyyyMMdd-HHmm').txt"
    Set-Content -Path $archivo -Value $lineas -Encoding UTF8 -ErrorAction Stop
    Write-Host ""
    Write-Host "Reporte guardado en: $archivo" -ForegroundColor Green
} catch { Write-Host "No pude guardar el reporte (¿disco lleno?)." -ForegroundColor Yellow }
if (-not $SinPausa -and -not $env:KITPC_NOPAUSE) { Read-Host "Enter para salir" | Out-Null }
