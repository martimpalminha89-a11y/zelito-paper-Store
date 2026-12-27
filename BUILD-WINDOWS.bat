@echo off
setlocal
cd /d "%~dp0"
title Compilar Zulito Store para Windows
where py >nul 2>&1 || (echo Instala Python 3.10+ neste PC de desenvolvimento para compilar. & pause & exit /b 1)
py -3 -m pip install --upgrade pip
if errorlevel 1 goto erro
py -3 -m pip install PySide6 PyInstaller
if errorlevel 1 goto erro
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --name ZulitoStore --icon logo.ico --add-data "logo.png;." --add-data "wallpapers;wallpapers" --collect-all PySide6 --hidden-import PySide6.QtMultimedia zulito.py
if errorlevel 1 goto erro
echo.
echo EXE criado em dist\ZulitoStore.exe
pause
exit /b 0
:erro
echo A compilacao falhou. Verifica a ligacao a Internet e as mensagens acima.
pause
exit /b 1
