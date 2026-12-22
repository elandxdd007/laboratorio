<#
  05 - OneDrive: dejar los archivos solo en la nube
  Kit "Automatiza tu PC con IA"

  Qué hace: marca los archivos de tu carpeta de OneDrive como "Liberar espacio".
  Siguen apareciendo en el Explorador y se bajan solos cuando los abres,
  pero dejan de ocupar lugar en el disco.
  Qué NO hace: no borra nada, ni en la PC ni en la nube.

  Importante: OneDrive tiene que estar abierto y con sesión iniciada.
  El espacio se libera de a poco: OneDrive primero sube lo que falte y después libera.
  Si tu OneDrive en la nube está lleno, los archivos que no se pudieron subir se quedan en la PC.

  Uso:
    .\05-OneDrive-Solo-Nube.ps1
    .\05-OneDrive-Solo-Nube.ps1 -Carpeta "C:\Users\tu-usuario\OneDrive\Videos"   (solo una subcarpeta)
#>
param(
    [string]$Carpeta = $env:OneDrive,
    [switch]$SinPreguntar,
    [switch]$SinPausa
)
if ($SinPreguntar) { $SinPausa = $true }

$ErrorActionPreference = "SilentlyContinue"
function Salir([int]$c) { if (-not $SinPausa -and -not $env:KITPC_NOPAUSE) { Read-Host "Enter para salir" | Out-Null }; exit $c }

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


Write-Host ""
Write-Host "=== OneDrive: liberar espacio en el disco ===" -ForegroundColor Cyan
if (-not $Carpeta) {
    # Si la variable de entorno no está, se busca la carpeta en la configuración de OneDrive.
    $envUsuario = Get-ItemProperty 'HKCU:\Environment' -ErrorAction SilentlyContinue
    foreach ($c in @($envUsuario.OneDrive, $envUsuario.OneDriveConsumer)) { if (-not $Carpeta -and $c -and (Test-Path -LiteralPath $c)) { $Carpeta = $c } }
    foreach ($cuenta in 'Personal', 'Business1') {
        if ($Carpeta) { break }
        $c = (Get-ItemProperty "HKCU:\Software\Microsoft\OneDrive\Accounts\$cuenta" -ErrorAction SilentlyContinue).UserFolder
        if ($c -and (Test-Path -LiteralPath $c)) { $Carpeta = $c; break }
    }
    if (-not $Carpeta -and (Test-Path "$env:USERPROFILE\OneDrive")) { $Carpeta = "$env:USERPROFILE\OneDrive" }
}
if (-not $Carpeta -or -not (Test-Path -LiteralPath $Carpeta)) { Write-Host "No encontré tu carpeta de OneDrive. Pásala con -Carpeta." -ForegroundColor Red; Salir 1 }
Write-Host "Carpeta: $Carpeta"

$tam = Get-TamanoCarpeta $Carpeta
$local = $tam.Local; $nube = $tam.Nube
Write-Host ("Ocupando lugar en el disco: {0:N2} GB" -f ($local / 1GB)) -ForegroundColor Yellow
Write-Host ("Ya solo en la nube:         {0:N2} GB" -f ($nube / 1GB))

if ($local -lt 100MB) { Write-Host "Casi todo ya está solo en la nube. Nada que hacer." -ForegroundColor Green; Salir 0 }

if (-not $SinPreguntar) {
    $r = Read-Host "¿Paso estos archivos a 'solo en la nube'? No se borra nada. Escribe SI"
    if ($r -ne "SI") { Write-Host "No cambié nada."; Salir 0 }
}

if (-not (Get-Process OneDrive -ErrorAction SilentlyContinue)) {
    $exe = @("$env:LOCALAPPDATA\Microsoft\OneDrive\OneDrive.exe", "$env:ProgramFiles\Microsoft OneDrive\OneDrive.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
    if ($exe) { Write-Host "OneDrive estaba cerrado; lo abro."; Start-Process $exe -ArgumentList "/background"; Start-Sleep 15 }
    else { Write-Host "OneDrive no está abierto y no lo encuentro. Ábrelo y vuelve a ejecutar esto." -ForegroundColor Red; Salir 1 }
}

Write-Host "Marcando archivos... (puede tardar)" -ForegroundColor Yellow
# +U = "solo en la nube" (unpinned), -P = quitar "mantener siempre en este dispositivo".
cmd /c "attrib +U -P `"$Carpeta\*`" /S /D" 2>&1 | Out-Null
Write-Host "Listo. OneDrive va a ir liberando el espacio en los próximos minutos u horas." -ForegroundColor Green
Write-Host "Si después de un día no bajó, fíjate en el ícono de la nube si tu OneDrive está lleno."
Salir 0
