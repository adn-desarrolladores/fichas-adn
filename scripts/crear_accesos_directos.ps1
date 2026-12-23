$ErrorActionPreference = 'Stop'
# Genera los accesos directos (doble clic) en la carpeta del laboratorio y en el Escritorio.
$lab = Split-Path -Parent $PSScriptRoot
$pyw = Join-Path $lab '.venv\Scripts\pythonw.exe'
$shell = New-Object -ComObject WScript.Shell

if (-not (Test-Path $pyw)) {
    Write-Error "No se encontro el entorno Python: $pyw"
    exit 1
}

$definiciones = @(
    @{ Carpeta = 'app-escritorio'; NombreLab = 'App con Illustrator.lnk'; NombreEscritorio = 'Fichas ADN - Con Illustrator.lnk'; Descripcion = 'Generador de fichas de vitrina con Adobe Illustrator' },
    @{ Carpeta = 'app-sin-illustrator'; NombreLab = 'App sin Illustrator (PDF).lnk'; NombreEscritorio = 'Fichas ADN - Sin Illustrator (PDF).lnk'; Descripcion = 'Generador de fichas de vitrina en PDF sin Illustrator' }
)

$destinos = @($lab)
$desktop = [Environment]::GetFolderPath('Desktop')
if ($desktop -and (Test-Path $desktop)) { $destinos += $desktop }

foreach ($d in $definiciones) {
    $appDir = Join-Path $lab $d.Carpeta
    if (-not (Test-Path (Join-Path $appDir 'tk.py'))) {
        Write-Error "No se encontro la aplicacion en: $appDir"
        exit 1
    }
    $icono = Join-Path $appDir 'logo-arr-del-norte-removebg-preview.ico'
    foreach ($destino in $destinos) {
        $nombre = if ($destino -eq $lab) { $d.NombreLab } else { $d.NombreEscritorio }
        $ruta = Join-Path $destino $nombre
        $sc = $shell.CreateShortcut($ruta)
        $sc.TargetPath = $pyw
        $sc.Arguments = 'tk.py'
        $sc.WorkingDirectory = $appDir
        $sc.IconLocation = "$icono,0"
        $sc.Description = $d.Descripcion
        $sc.WindowStyle = 1
        $sc.Save()
        Write-Output "Acceso directo creado: $ruta"
    }
}

Write-Output "Listo. Doble clic en cualquiera de los accesos directos para abrir la aplicacion."
