@echo off
set "SOS=C:\Users\demst\Documents\SOS"
set "IHM=%SOS%\Projet_M2\IHM_Projet"

echo Test des chemins...
if not exist "%SOS%\Scripts\activate.bat" (
    echo [MANQUE] Venv : %SOS%\Scripts\activate.bat
    goto fin
)
echo [OK] Venv

if not exist "%IHM%\main.py" (
    echo [MANQUE] main.py : %IHM%\main.py
    echo.
    echo Contenu de Projet_M2 :
    dir /b "%SOS%\Projet_M2"
    goto fin
)
echo [OK] main.py
echo.

call "%SOS%\Scripts\activate.bat"
cd /d "%IHM%"
python main.py

:fin
echo.
echo Termine.
pause
