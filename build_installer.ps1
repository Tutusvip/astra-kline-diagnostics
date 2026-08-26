# Gera um instalador de verdade (.exe com assistente, atalhos e
# desinstalador) a partir do executavel portatil. Requer o Inno Setup
# instalado (https://jrsoftware.org/isinfo.php, ou "winget install
# JRSoftware.InnoSetup").
#
# Uso:
#   .\build_exe.ps1          (gera dist\AstraKLineDiagnostics.exe primeiro)
#   .\build_installer.ps1
#
# Resultado: dist\AstraKLineDiagnostics-Setup.exe

$iscc = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if (-not $iscc) {
    $candidate = "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
    if (Test-Path $candidate) {
        $iscc = $candidate
    } else {
        $candidate86 = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
        if (Test-Path $candidate86) {
            $iscc = $candidate86
        }
    }
}

if (-not $iscc) {
    Write-Error "ISCC.exe (Inno Setup) nao encontrado. Instale com: winget install JRSoftware.InnoSetup"
    exit 1
}

if (-not (Test-Path "dist\AstraKLineDiagnostics.exe")) {
    Write-Error "dist\AstraKLineDiagnostics.exe nao existe. Rode .\build_exe.ps1 primeiro."
    exit 1
}

& $iscc installer.iss

Write-Host ""
Write-Host "Instalador gerado em: dist\AstraKLineDiagnostics-Setup.exe"
