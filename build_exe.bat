@echo off
chcp 65001 >nul
echo ============================================
echo  TenderCheck - EXE erstellen
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [FEHLER] Python nicht gefunden. Bitte Python 3.10+ installieren.
    pause
    exit /b 1
)

python -m pip install -r requirements.txt pyinstaller

python -m PyInstaller --clean --noconfirm TenderCheck.spec

echo.
echo Fertig! Die Datei liegt hier:
echo   dist\TenderCheck.exe
echo Diese einzelne Datei kann im ganzen Unternehmen verteilt werden -
echo Python muss auf den Ziel-PCs NICHT installiert sein.
pause
