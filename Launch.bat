@echo off
set "SOS=C:\Users\demst\Documents\SOS"
set "VENV=%SOS%\.venv"
set "IHM=%SOS%\Projet_M2\IHM_Projet"

echo Test des chemins...
if not exist "%SOS%" (
    echo [MANQUE] Dossier SOS : %SOS%
    goto fin
)
echo [OK] Dossier SOS

if not exist "%VENV%\Scripts\activate.bat" (
    echo [MANQUE] Venv : %VENV%\Scripts\activate.bat
    echo.
    echo Contenu du dossier SOS :
    dir /b "%SOS%"
    goto fin
)
echo [OK] Venv

if not exist "%IHM%\main.py" (
    echo [MANQUE] main.py : %IHM%\main.py
    echo.
    echo Contenu du dossier SOS :
    dir /b "%SOS%"
    goto fin
)
echo [OK] main.py
echo.

call "%VENV%\Scripts\activate.bat"
cd /d "%IHM%"
python main.py

:fin
echo.
echo Termine.
pause
