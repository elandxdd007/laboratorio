<#
  03 - Mover una carpeta a otro disco, verificando la copia
  Kit "Automatiza tu PC con IA"

  Qué hace:
    1. Revisa que en el destino haya espacio.
    2. Copia la carpeta con robocopy (incluido en Windows), conservando fechas.
    3. Verifica que la copia sea idéntica (mismos archivos y tamaños).
    4. Solo si pides -BorrarOrigen, y solo si la verificación salió bien, te pregunta
       y borra la carpeta original para liberar espacio.

  Por defecto NO borra nada: solo copia y verifica.

  Uso:
    .\03-Mover-Verificado.ps1 -Origen "C:\Fotos viejas" -Destino "D:\Fotos viejas"
    .\03-Mover-Verificado.ps1 -Origen "C:\Fotos viejas" -Destino "D:\Fotos viejas" -BorrarOrigen
#>
param(
    [Parameter(Mandatory = $true)][string]$Origen,
    [Parameter(Mandatory = $true)][string]$Destino,
    [switch]$BorrarOrigen,
    [switch]$SinPausa
)

$ErrorActionPreference = "Stop"
$Origen = $Origen.TrimEnd("\"); $Destino = $Destino.TrimEnd("\")

function Salir([int]$codigo) { if (-not $SinPausa -and -not $env:KITPC_NOPAUSE) { Read-Host "Enter para salir" | Out-Null }; exit $codigo }

if (-not (Test-Path -LiteralPath $Origen -PathType Container)) { Write-Host "No existe la carpeta de origen: $Origen" -ForegroundColor Red; Salir 1 }
if ([IO.Path]::GetFullPath($Destino).StartsWith([IO.Path]::GetFullPath($Origen) + "\", [StringComparison]::OrdinalIgnoreCase)) {
    Write-Host "El destino no puede estar adentro del origen." -ForegroundColor Red; Salir 1
}

Write-Host ""
Write-Host "=== Mover verificado ===" -ForegroundColor Cyan
Write-Host "Origen:  $Origen"
Write-Host "Destino: $Destino"

$datos = Get-ChildItem -LiteralPath $Origen -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum
$bytes = [long]$datos.Sum; $archivos = $datos.Count
Write-Host ("Tamaño: {0:N2} GB en {1} archivos" -f ($bytes / 1GB), $archivos)

$unidadDestino = ([IO.Path]::GetPathRoot([IO.Path]::GetFullPath($Destino))).TrimEnd(':', '\')
$libre = (Get-PSDrive $unidadDestino).Free
if ($libre -lt ($bytes * 1.05)) {
    Write-Host ("No hay espacio suficiente en {0}: hay {1:N2} GB libres y se necesitan {2:N2} GB." -f $unidadDestino, ($libre / 1GB), ($bytes / 1GB)) -ForegroundColor Red
    Salir 1
}

$log = Join-Path $env:TEMP ("kitpc-robocopy-{0}.log" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))
Write-Host "Copiando... (no cierres esta ventana)" -ForegroundColor Yellow
robocopy "$Origen" "$Destino" /E /COPY:DAT /DCOPY:DAT /R:1 /W:1 /NP /NFL /NDL "/LOG:$log" | Out-Null
$rc = $LASTEXITCODE
if ($rc -ge 8) { Write-Host "La copia tuvo errores (código $rc). No se borró nada. Detalle en: $log" -ForegroundColor Red; Salir 1 }

Write-Host "Verificando la copia..." -ForegroundColor Yellow
robocopy "$Origen" "$Destino" /L /E /R:0 /W:0 /NP /NFL /NDL /NJH /NJS | Out-Null
$verif = $LASTEXITCODE
# Bits de robocopy: 1 = faltaría copiar algo, 4 = archivos distintos, 8 = errores.
$destDatos = Get-ChildItem -LiteralPath $Destino -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum
$ok = (($verif -band 13) -eq 0) -and ($destDatos.Count -ge $archivos) -and ([long]$destDatos.Sum -ge $bytes)

if (-not $ok) {
    Write-Host "La verificación NO dio igual. El original queda intacto. Detalle en: $log" -ForegroundColor Red
    Salir 1
}
Write-Host ("Copia verificada: {0} archivos, {1:N2} GB, idéntica al original." -f $archivos, ($bytes / 1GB)) -ForegroundColor Green

if ($BorrarOrigen) {
    Write-Host ""
    Write-Host "Ahora se puede borrar el original para liberar espacio. Esto es PERMANENTE (no va a la papelera)." -ForegroundColor Yellow
    $r = Read-Host "Escribe SI para borrar $Origen"
    if ($r -eq "SI") {
        Remove-Item -LiteralPath $Origen -Recurse -Force
        if (Test-Path -LiteralPath $Origen) { Write-Host "Quedaron archivos en uso en el origen; cierra los programas y vuelve a intentarlo." -ForegroundColor DarkYellow }
        else { Write-Host "Original borrado. Tus archivos están en: $Destino" -ForegroundColor Green }
    } else { Write-Host "No borré el original." }
} else {
    Write-Host "El original sigue en su lugar. Para liberar espacio, vuelve a ejecutarlo con -BorrarOrigen."
}
Salir 0
