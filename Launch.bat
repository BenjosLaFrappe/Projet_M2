@echo off
cd /d "%~dp0"
call conda activate projet_m2
python IHM_Projet\main.py
