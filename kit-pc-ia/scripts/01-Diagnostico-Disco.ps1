<#
  01 - Diagnóstico de disco
  Kit "Automatiza tu PC con IA"

  Qué hace: muestra qué carpetas ocupan más espacio en un disco.
  Qué NO hace: no borra, no mueve y no cambia nada. Solo mira.

  Uso:
    Clic derecho > "Ejecutar con PowerShell"
    o en PowerShell:  .\01-Diagnostico-Disco.ps1 -Unidad C -Top 25
#>
param(
    [string]$Unidad = "C",
    [int]$Top = 25,
    [string]$Salida = "",
    [switch]$SinPausa
)

$ErrorActionPreference = "SilentlyContinue"
$Unidad = $Unidad.TrimEnd(":", "\")
$raiz = "$($Unidad):\"

# --- Medidor rápido de carpetas (usa la API de Windows directamente; si no se puede, usa el método lento) ---
$codigoMedidor = @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class KitPCTamano {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct WIN32_FIND_DATA {
        public uint dwFileAttributes;
        public System.Runtime.InteropServices.ComTypes.FILETIME c, a, w;
        public uint nFileSizeHigh, nFileSizeLow, dwReserved0, dwReserved1;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 260)] public string cFileName;
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 14)] public string cAlternateFileName;
    }
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern IntPtr FindFirstFileExW(string f, int infoLevel, out WIN32_FIND_DATA d, int searchOp, IntPtr filter, int flags);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern bool FindNextFileW(IntPtr h, out WIN32_FIND_DATA d);
    [DllImport("kernel32.dll")]
    static extern bool FindClose(IntPtr h);
    // Devuelve { bytes en disco, bytes solo en la nube }. No sigue enlaces (junctions/symlinks).
    public static long[] Medir(string ruta) {
        long local = 0, nube = 0;
        var pila = new Stack<string>();
        pila.Push(ruta.StartsWith(@"\\?\") ? ruta.TrimEnd('\\') : @"\\?\" + ruta.TrimEnd('\\'));
        while (pila.Count > 0) {
            string dir = pila.Pop();
            WIN32_FIND_DATA d;
            IntPtr h = FindFirstFileExW(dir + @"\*", 1, out d, 0, IntPtr.Zero, 2);
            if (h == new IntPtr(-1)) continue;
            do {
                if (d.cFileName == "." || d.cFileName == "..") continue;
                uint at = d.dwFileAttributes;
                if ((at & 0x10) != 0) {
                    if ((at & 0x400) != 0 && (d.dwReserved0 & 0x20000000) != 0) continue;
                    pila.Push(dir + @"\" + d.cFileName);
                } else {
                    long len = ((long)d.nFileSizeHigh << 32) | d.nFileSizeLow;
                    if ((at & 0x441000) != 0) nube += len; else local += len;
                }
            } while (FindNextFileW(h, out d));
            FindClose(h);
        }
        return new long[] { local, nube };
    }
    // true si la carpeta es un enlace (junction o symlink). Las carpetas de OneDrive/Dropbox no cuentan como enlace.
    public static bool EsEnlace(string ruta) {
        WIN32_FIND_DATA d;
        string p = ruta.StartsWith(@"\\?\") ? ruta.TrimEnd('\\') : @"\\?\" + ruta.TrimEnd('\\');
        IntPtr h = FindFirstFileExW(p, 1, out d, 0, IntPtr.Zero, 0);
        if (h == new IntPtr(-1)) return false;
        FindClose(h);
        return (d.dwFileAttributes & 0x400) != 0 && (d.dwReserved0 & 0x20000000) != 0;
    }
}
'@
$script:medidorRapido = $false
try {
    if (-not ('KitPCTamano' -as [type])) { Add-Type -TypeDefinition $codigoMedidor -Language CSharp -ErrorAction Stop }
    $script:medidorRapido = $true
} catch { }

function Get-TamanoCarpeta([string]$Ruta) {
    # Suma solo lo que de verdad está en el disco.
    # Los archivos "solo en la nube" (OneDrive, Dropbox) no ocupan espacio local y se cuentan aparte.
    if ($script:medidorRapido) {
        $r = [KitPCTamano]::Medir($Ruta)
        return [pscustomobject]@{ Local = $r[0]; Nube = $r[1] }
    }
    $local = [long]0; $nube = [long]0
    foreach ($f in (Get-ChildItem -LiteralPath $Ruta -Recurse -File -Force -ErrorAction SilentlyContinue)) {
        if (([int]$f.Attributes -band 0x441000) -ne 0) { $nube += $f.Length } else { $local += $f.Length }
    }
    [pscustomobject]@{ Local = $local; Nube = $nube }
}
# --- fin del medidor ---

function Es-Enlace($item) {
    # Los enlaces (junctions como "Documents and Settings") no se miden para no contar dos veces.
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -eq 0) { return $false }
    if ($script:medidorRapido) { return [KitPCTamano]::EsEnlace($item.FullName) }
    return ($item.Attributes -band [IO.FileAttributes]::System) -ne 0
}

$disco = Get-PSDrive -Name $Unidad -PSProvider FileSystem
if (-not $disco) { Write-Host "No encuentro la unidad $Unidad." -ForegroundColor Red; Read-Host "Enter para salir"; exit 1 }

$libreGB = [math]::Round($disco.Free / 1GB, 1)
$usadoGB = [math]::Round($disco.Used / 1GB, 1)
Write-Host ""
Write-Host "=== Diagnóstico del disco $Unidad ===" -ForegroundColor Cyan
Write-Host "Usado: $usadoGB GB   Libre: $libreGB GB"
Write-Host "Midiendo carpetas... (puede tardar varios minutos en discos grandes)" -ForegroundColor Yellow
Write-Host "C:\Windows no se mide: es del sistema y no se debe tocar. Para limpiarlo usa el Liberador de espacio de Windows." -ForegroundColor DarkGray

# Qué medir: las carpetas de primer nivel del disco, las de tu usuario y las de AppData.
$objetivos = @()
$objetivos += Get-ChildItem $raiz -Directory -Force | Where-Object { -not (Es-Enlace $_) -and $_.Name -notin @('System Volume Information', 'Users', 'Windows') }
if ($env:USERPROFILE -like "$($Unidad):*") {
    $objetivos += Get-ChildItem $env:USERPROFILE -Directory -Force | Where-Object { -not (Es-Enlace $_) -and $_.Name -ne 'AppData' }
    foreach ($sub in 'AppData\Local', 'AppData\Roaming', 'AppData\LocalLow') {
        $p = Join-Path $env:USERPROFILE $sub
        if (Test-Path $p) { $objetivos += Get-ChildItem $p -Directory -Force | Where-Object { -not (Es-Enlace $_) } }
    }
}

# Carpetas conocidas que son caché y se pueden limpiar con el script 02.
$cache = @('Temp', 'CrashDumps', 'DXCache', 'GLCache', 'npm-cache', 'pip', 'uv', 'Yarn', 'D3DSCache', 'NVIDIA', 'Download')

$resultados = @()
$i = 0
foreach ($o in $objetivos) {
    $i++
    Write-Progress -Activity "Midiendo carpetas" -Status $o.FullName -PercentComplete ([math]::Min(100, $i * 100 / [math]::Max(1, $objetivos.Count)))
    $t = Get-TamanoCarpeta $o.FullName
    $resultados += [pscustomobject]@{
        GB_en_disco = [math]::Round($t.Local / 1GB, 2)
        GB_en_nube  = [math]::Round($t.Nube / 1GB, 2)
        Carpeta     = $o.FullName
        Nota        = $(if ($cache -contains $o.Name) { "caché (ver script 02)" } elseif ($t.Nube -gt 0) { "tiene archivos en la nube" } else { "" })
    }
}
Write-Progress -Activity "Midiendo carpetas" -Completed

# Archivos grandes sueltos en la raíz (hiberfil.sys, pagefile.sys, etc.)
$sueltos = Get-ChildItem $raiz -File -Force | Where-Object { $_.Length -gt 500MB } | ForEach-Object {
    [pscustomobject]@{ GB_en_disco = [math]::Round($_.Length / 1GB, 2); GB_en_nube = 0; Carpeta = $_.FullName; Nota = "archivo del sistema" }
}

$lista = @($resultados + $sueltos) | Sort-Object GB_en_disco -Descending | Select-Object -First $Top
$lista | Format-Table -AutoSize -Wrap | Out-Host

# Guardar el reporte. Si el disco está lleno, se intenta en otra unidad.
$texto = @()
$texto += "Diagnóstico del disco $Unidad - $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
$texto += "Usado: $usadoGB GB   Libre: $libreGB GB"
$texto += ""
$texto += ($lista | Format-Table -AutoSize -Wrap | Out-String -Width 250)

$candidatos = @()
if ($Salida) { $candidatos += $Salida }
$candidatos += (Join-Path $PSScriptRoot "reportes")
$candidatos += Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Free -gt 100MB -and $_.Name -ne $Unidad } | ForEach-Object { "$($_.Name):\KitPC-reportes" }

$guardado = $false
foreach ($dir in $candidatos) {
    try {
        New-Item -ItemType Directory -Path $dir -Force -ErrorAction Stop | Out-Null
        $archivo = Join-Path $dir "diagnostico-disco-$Unidad-$(Get-Date -Format 'yyyyMMdd-HHmm').txt"
        Set-Content -Path $archivo -Value $texto -Encoding UTF8 -ErrorAction Stop
        Write-Host "Reporte guardado en: $archivo" -ForegroundColor Green
        $guardado = $true; break
    } catch { }
}
if (-not $guardado) { Write-Host "No pude guardar el reporte (¿disco lleno?). Copia la tabla de arriba." -ForegroundColor Yellow }

Write-Host ""
Write-Host "Próximo paso: las carpetas marcadas como 'caché' se limpian con 02-Limpiar-Caches.ps1." -ForegroundColor Cyan
Write-Host "Lo que quieras conservar pero no en este disco, muévelo con 03-Mover-Verificado.ps1."
if (-not $SinPausa -and -not $env:KITPC_NOPAUSE) { Read-Host "Enter para salir" | Out-Null }
