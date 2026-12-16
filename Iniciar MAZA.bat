@echo off
cd /d "%~dp0"
title Auto Repuestos MAZA
echo Abre http://127.0.0.1:5050 y manten esta ventana abierta.
python app.py --abrir
if errorlevel 1 pause
