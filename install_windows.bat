@echo off
chcp 65001 >nul
echo ============================================
echo  TenderCheck - Installation
echo  LV-Prüfung · Eckert & Partner
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [FEHLER] Python wurde nicht gefunden.
    echo Bitte Python 3.10+ von https://www.python.org herunterladen
    echo und beim Installieren "Add python.exe to PATH" aktivieren.
    pause
    exit /b 1
)

echo Installiere benötigte Pakete ...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo.
echo Installation abgeschlossen. Start mit: start_windows.bat
pause
