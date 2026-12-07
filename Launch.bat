@echo off
cd /d "%~dp0IHM_Projet"
echo Dossier : %CD%
echo.
python main.py
echo.
echo Code de sortie : %ERRORLEVEL%
pause
