<#
  04 - Que la PC no se suspenda ni hiberne sola
  Kit "Automatiza tu PC con IA"

  Qué hace: pone "Nunca" en suspender e hibernar, enchufada y con batería.
  La pantalla se sigue apagando sola (eso no apaga la PC).
  Antes de cambiar nada guarda tus valores actuales, así puedes volver atrás.

  Uso:
    .\04-No-Suspender.ps1            -> aplica el cambio
    .\04-No-Suspender.ps1 -Ver       -> solo muestra cómo está ahora
    .\04-No-Suspender.ps1 -Restaurar -> vuelve a los valores que tenías antes
#>
param(
    [switch]$Ver,
    [switch]$Restaurar,
    [switch]$SinPausa
)

$respaldo = Join-Path $env:LOCALAPPDATA "KitPC\energia-respaldo.json"

function Get-Valor([string]$sub, [string]$ajuste) {
    # powercfg devuelve los valores en segundos, en hexadecimal; el penúltimo es enchufada (AC) y el último batería (DC).
    $hex = (powercfg /query SCHEME_CURRENT $sub $ajuste) | Select-String -Pattern '0x[0-9a-fA-F]{8}' -AllMatches |
        ForEach-Object { $_.Matches } | ForEach-Object { $_.Value }
    if ($hex.Count -lt 2) { return $null }
    [pscustomobject]@{ AC_min = [int]([Convert]::ToInt32($hex[-2], 16) / 60); DC_min = [int]([Convert]::ToInt32($hex[-1], 16) / 60) }
}

function Texto([int]$m) { if ($m -eq 0) { "Nunca" } else { "$m min" } }

function Mostrar {
    $s = Get-Valor SUB_SLEEP STANDBYIDLE
    $h = Get-Valor SUB_SLEEP HIBERNATEIDLE
    $p = Get-Valor SUB_VIDEO VIDEOIDLE
    Write-Host ("Suspender:        enchufada {0,-8} batería {1}" -f (Texto $s.AC_min), (Texto $s.DC_min))
    Write-Host ("Hibernar:         enchufada {0,-8} batería {1}" -f (Texto $h.AC_min), (Texto $h.DC_min))
    Write-Host ("Apagar pantalla:  enchufada {0,-8} batería {1}" -f (Texto $p.AC_min), (Texto $p.DC_min))
    return @{ Suspender = $s; Hibernar = $h }
}

Write-Host ""
Write-Host "=== Energía: que la PC no se duerma sola ===" -ForegroundColor Cyan
Write-Host "Cómo está ahora:" -ForegroundColor Yellow
$actual = Mostrar

if ($Ver) { if (-not $SinPausa -and -not $env:KITPC_NOPAUSE) { Read-Host "Enter para salir" | Out-Null }; exit 0 }

if ($Restaurar) {
    if (-not (Test-Path $respaldo)) { Write-Host "No encontré un respaldo guardado; no cambié nada." -ForegroundColor Red; if (-not $SinPausa -and -not $env:KITPC_NOPAUSE) { Read-Host "Enter para salir" | Out-Null }; exit 1 }
    $r = Get-Content $respaldo -Raw | ConvertFrom-Json
    powercfg /change standby-timeout-ac $r.Suspender.AC_min | Out-Null
    powercfg /change standby-timeout-dc $r.Suspender.DC_min | Out-Null
    powercfg /change hibernate-timeout-ac $r.Hibernar.AC_min | Out-Null
    powercfg /change hibernate-timeout-dc $r.Hibernar.DC_min | Out-Null
    Write-Host "Restaurado. Cómo quedó:" -ForegroundColor Green
    Mostrar | Out-Null
    if (-not $SinPausa -and -not $env:KITPC_NOPAUSE) { Read-Host "Enter para salir" | Out-Null }; exit 0
}

# Guardar respaldo solo la primera vez (para no pisar tus valores originales con "Nunca").
if (-not (Test-Path $respaldo)) {
    New-Item -ItemType Directory -Path (Split-Path $respaldo) -Force | Out-Null
    $actual | ConvertTo-Json | Set-Content $respaldo -Encoding UTF8
    Write-Host "Guardé tus valores actuales en: $respaldo" -ForegroundColor DarkGray
}

powercfg /change standby-timeout-ac 0 | Out-Null
powercfg /change standby-timeout-dc 0 | Out-Null
powercfg /change hibernate-timeout-ac 0 | Out-Null
powercfg /change hibernate-timeout-dc 0 | Out-Null

Write-Host ""
Write-Host "Listo. Cómo quedó:" -ForegroundColor Green
Mostrar | Out-Null
Write-Host ""
Write-Host "Ojo con la batería: si la PC queda sin enchufar y la batería se agota, Windows igual la apaga para protegerla." -ForegroundColor DarkYellow
Write-Host "Para volver atrás: .\04-No-Suspender.ps1 -Restaurar"
if (-not $SinPausa -and -not $env:KITPC_NOPAUSE) { Read-Host "Enter para salir" | Out-Null }
