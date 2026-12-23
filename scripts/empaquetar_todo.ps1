param(
    [switch]$SaltarPyInstaller,
    [switch]$SaltarInstaladores,
    [switch]$SaltarPortables
)
$ErrorActionPreference = 'Stop'
# Empaqueta todo el laboratorio:
#   1. PyInstaller (ambas apps) -> dist\app-escritorio y dist\app-sin-illustrator
#   2. Inno Setup (ambos instaladores) -> distribucion\Instalador-*.exe
#   3. ZIP portables -> distribucion\*-Portable.zip
#   4. SHA256SUMS.txt y LEEME.txt en distribucion\
$lab = Split-Path -Parent $PSScriptRoot
$py = Join-Path $lab '.venv\Scripts\python.exe'
$dist = Join-Path $lab 'distribucion'

$candidatos = @()
if ($env:LOCALAPPDATA) { $candidatos += (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe') }
if (${env:ProgramFiles(x86)}) { $candidatos += (Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe') }
if ($env:ProgramFiles) { $candidatos += (Join-Path $env:ProgramFiles 'Inno Setup 6\ISCC.exe') }
$iscc = $candidatos | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) {
    $cmd = Get-Command iscc -ErrorAction SilentlyContinue
    if ($cmd) { $iscc = $cmd.Source }
}

if (-not $SaltarPyInstaller) {
    $builds = @(
        @{ App = 'app-escritorio'; Dist = 'app-escritorio' },
        @{ App = 'app-sin-illustrator'; Dist = 'app-sin-illustrator' }
    )
    foreach ($b in $builds) {
        Write-Host "=== PyInstaller: $($b.App) ==="
        Push-Location (Join-Path $lab $b.App)
        try {
            $distPath = Join-Path $lab "dist\$($b.Dist)"
            $workPath = Join-Path $lab "scratch\build_pyinstaller\$($b.App)"
            & $py -W ignore -m PyInstaller --noconfirm --clean --distpath $distPath --workpath $workPath 'tk.spec'
            if ($LASTEXITCODE -ne 0) { throw "PyInstaller fallo para $($b.App) (codigo $LASTEXITCODE)" }
        } finally {
            Pop-Location
        }
    }
}

if (-not $SaltarInstaladores) {
    if (-not $iscc) {
        throw 'No se encontro Inno Setup 6 (ISCC.exe). Instalalo con: winget install --id JRSoftware.InnoSetup -e --scope user'
    }
    foreach ($iss in @('FichasADN-ConIllustrator.iss', 'FichasADN-SinIllustrator.iss')) {
        Write-Host "=== Inno Setup: $iss ==="
        & $iscc (Join-Path $lab "instaladores\$iss")
        if ($LASTEXITCODE -ne 0) { throw "ISCC fallo para $iss (codigo $LASTEXITCODE)" }
    }
}

if (-not $SaltarPortables) {
    Write-Host '=== ZIP portables ==='
    & $py (Join-Path $lab 'scripts\empaquetar_portables.py')
    if ($LASTEXITCODE -ne 0) { throw 'Fallo el empaquetado de los ZIP portables' }
}

New-Item -ItemType Directory -Force -Path $dist | Out-Null
$hashes = Get-ChildItem $dist -File | Where-Object { $_.Extension -in '.zip', '.exe' } | Sort-Object Name | ForEach-Object {
    $h = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.ToLower()
    '{0}  {1}' -f $h, $_.Name
}
$hashes | Set-Content -Path (Join-Path $dist 'SHA256SUMS.txt') -Encoding ASCII
Write-Host ''
Write-Host '=== Distribucion lista ==='
Get-ChildItem $dist -File | Sort-Object Name | ForEach-Object {
    Write-Host ('  {0,8:N1} MB  {1}' -f ($_.Length / 1MB), $_.Name)
}
$hashes | ForEach-Object { Write-Host $_ }
