# Gera um executavel portatil (.exe) da GUI, sem precisar de Python instalado
# na maquina de destino.
#
# Uso:
#   pip install -r requirements-dev.txt
#   .\build_exe.ps1
#
# Resultado: dist\AstraKLineDiagnostics.exe

python -m PyInstaller `
    --name AstraKLineDiagnostics `
    --onefile `
    --windowed `
    --icon gui\assets\icon.ico `
    --add-data "gui\assets;gui\assets" `
    --collect-data customtkinter `
    --noconfirm `
    gui_main.py

Write-Host ""
Write-Host "Executavel gerado em: dist\AstraKLineDiagnostics.exe"
Write-Host "Copie esse arquivo para outro computador Windows -- nao precisa instalar Python nem nenhuma dependencia."
