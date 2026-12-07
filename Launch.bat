@echo off
rem 1. Aller dans le dossier SOS
cd /d "C:\Users\demst\Documents\SOS"

rem 2. Activer le venv (adapter ".venv" si ton dossier s'appelle autrement)
call .venv\Scripts\activate.bat

rem 3. Aller dans le dossier IHM_Projet
cd /d "C:\Users\demst\Documents\SOS\Projet_M2\IHM_Projet"

rem 4. Lancer le programme
python main.py

rem Garde la fenetre ouverte
echo.
echo Programme termine (code %ERRORLEVEL%).
pause
