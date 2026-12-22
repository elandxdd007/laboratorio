<#
  02 - Limpiar cachés y temporales
  Kit "Automatiza tu PC con IA"

  Qué hace: borra SOLO cachés y temporales conocidos, que los programas vuelven a crear solos
  (temporales de Windows, volcados de errores, caché de shaders de la placa de video,
  cachés de npm, pip, uv y Yarn).
  Qué NO hace: no toca tus documentos, fotos, juegos guardados ni programas.

  Por defecto primero MUESTRA cuánto liberaría y te pregunta. Solo borra si escribes SI.

  Uso:
    Clic derecho > "Ejecutar con PowerShell"
    o en PowerShell:  .\02-Limpiar-Caches.ps1
    Sin preguntas (para automatizarlo):  .\02-Limpiar-Caches.ps1 -SinPreguntar
#>
param(
    [switch]$SinPreguntar,
    [switch]$SinPausa
)
if ($SinPreguntar) { $SinPausa = $true }

$ErrorActionPreference = "SilentlyContinue"
$L = $env:LOCALAPPDATA

# Lista blanca: solo estas carpetas. Se borra su CONTENIDO, la carpeta queda.
$objetivos = @(
    @{ Nombre = "Temporales de tu usuario";            Ruta = $env:TEMP },
    @{ Nombre = "Volcados de errores (CrashDumps)";    Ruta = "$L\CrashDumps" },
    @{ Nombre = "Caché de shaders NVIDIA (DX)";        Ruta = "$L\NVIDIA\DXCache" },
    @{ Nombre = "Caché de shaders NVIDIA (GL)";        Ruta = "$L\NVIDIA\GLCache" },
    @{ Nombre = "Caché de shaders AMD";                Ruta = "$L\AMD\DxCache" },
    @{ Nombre = "Caché de shaders de DirectX";         Ruta = "$L\D3DSCache" },
    @{ Nombre = "Caché de npm (Node.js)";              Ruta = "$L\npm-cache" },
    @{ Nombre = "Caché de pip (Python)";               Ruta = "$L\pip\cache" },
    @{ Nombre = "Caché de uv (Python)";                Ruta = "$L\uv\cache" },
    @{ Nombre = "Caché de Yarn";                       Ruta = "$L\Yarn\Cache" },
    @{ Nombre = "Temporales de Windows (admin)";       Ruta = "$env:WINDIR\Temp" },
    @{ Nombre = "Descargas viejas de Windows Update (admin)"; Ruta = "$env:WINDIR\SoftwareDistribution\Download" }
)

function Get-Bytes([string]$Ruta) {
    (Get-ChildItem -LiteralPath $Ruta -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
}

$esAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

Write-Host ""
Write-Host "=== Limpieza de cachés y temporales ===" -ForegroundColor Cyan
Write-Host "Midiendo..." -ForegroundColor Yellow

$plan = @()
foreach ($o in $objetivos) {
    if (-not $o.Ruta -or -not (Test-Path -LiteralPath $o.Ruta)) { continue }
    if ($o.Nombre -like "*(admin)*" -and -not $esAdmin) {
        $plan += [pscustomobject]@{ Nombre = $o.Nombre; Ruta = $o.Ruta; GB = $null; Estado = "necesita abrir PowerShell como administrador" }
        continue
    }
    $b = Get-Bytes $o.Ruta
    if ($b -gt 0) { $plan += [pscustomobject]@{ Nombre = $o.Nombre; Ruta = $o.Ruta; GB = [math]::Round($b / 1GB, 2); Estado = "se puede limpiar" } }
}

if (-not $plan) { Write-Host "No encontré cachés para limpiar. Todo limpio." -ForegroundColor Green; if (-not $SinPausa -and -not $env:KITPC_NOPAUSE) { Read-Host "Enter para salir" | Out-Null }; exit 0 }

$plan | Format-Table Nombre, GB, Estado -AutoSize
$total = ($plan | Where-Object { $_.GB } | Measure-Object GB -Sum).Sum
Write-Host ("Total que se puede liberar: {0:N2} GB" -f $total) -ForegroundColor Green

if (-not $SinPreguntar) {
    $r = Read-Host "¿Borro estos cachés? Se regeneran solos. Escribe SI para confirmar"
    if ($r -ne "SI") { Write-Host "No borré nada." -ForegroundColor Yellow; if (-not $SinPausa -and -not $env:KITPC_NOPAUSE) { Read-Host "Enter para salir" | Out-Null }; exit 0 }
}

$libreAntes = (Get-PSDrive ($env:SystemDrive.TrimEnd(':'))).Free
foreach ($p in $plan | Where-Object { $_.GB }) {
    Write-Host "Limpiando: $($p.Nombre)..."
    Get-ChildItem -LiteralPath $p.Ruta -Force -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    $queda = Get-Bytes $p.Ruta
    if ($queda -gt 0) { Write-Host ("   quedaron {0:N2} GB en uso por algún programa (es normal)" -f ($queda / 1GB)) -ForegroundColor DarkYellow }
}
$libreDespues = (Get-PSDrive ($env:SystemDrive.TrimEnd(':'))).Free
Write-Host ("Listo. Liberaste {0:N2} GB en {1}" -f (($libreDespues - $libreAntes) / 1GB), $env:SystemDrive) -ForegroundColor Green
if (-not $SinPausa -and -not $env:KITPC_NOPAUSE) { Read-Host "Enter para salir" | Out-Null }
