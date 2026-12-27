@echo off
setlocal
title Instalar Zulito Store
cd /d "%~dp0"
if not exist zulito.py goto semzip
if not exist extras.py goto semzip
set "DEST=%LOCALAPPDATA%\Programs\ZulitoStore"
set "LOG=%TEMP%\zulito_instalar.log"
set "VPY=%DEST%\env\Scripts\python.exe"
set "VPYW=%DEST%\env\Scripts\pythonw.exe"
echo Instalacao em %date% %time% > "%LOG%"

echo [1/4] A fechar a versao antiga...
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and ($_.CommandLine -like '*zulito.py*' -or $_.CommandLine -like '*arrancar.py*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >> "%LOG%" 2>&1

echo [2/4] A procurar o Python...
"%VPY%" -c "import sys" >nul 2>&1 && goto pacotes
call :procurar
if defined PYEXE goto ambiente
echo A instalar o Python 3.12...
winget install -e --id Python.Python.3.12 --scope user --accept-source-agreements --accept-package-agreements >> "%LOG%" 2>&1
call :procurar
if not defined PYEXE goto sempython

:ambiente
if exist "%DEST%\env" rmdir /s /q "%DEST%\env"
"%PYEXE%" %PYARG% -m venv "%DEST%\env" >> "%LOG%" 2>&1 || goto erro

:pacotes
echo [3/4] A instalar os componentes, pode demorar uns minutos...
"%VPY%" -c "from PySide6 import QtWidgets, QtMultimedia" >nul 2>&1 && goto copiar
"%VPY%" -m pip install --upgrade pip >> "%LOG%" 2>&1
"%VPY%" -m pip install PySide6 >> "%LOG%" 2>&1 || goto erro
"%VPY%" -c "from PySide6 import QtWidgets, QtMultimedia" >> "%LOG%" 2>&1 || goto erro

:copiar
echo [4/4] A copiar a app...
copy /y *.py "%DEST%\" >> "%LOG%" 2>&1 || goto erro
copy /y logo.* "%DEST%\" >> "%LOG%" 2>&1 || goto erro
if exist wallpapers xcopy /y /i /q wallpapers "%DEST%\wallpapers" >> "%LOG%" 2>&1
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Zulito Store.lnk'); $s.TargetPath=$env:VPYW; $s.Arguments=[char]34+$env:DEST+'\arrancar.py'+[char]34; $s.WorkingDirectory=$env:DEST; $s.IconLocation=$env:DEST+'\logo.ico'; $s.Save()" >> "%LOG%" 2>&1 || goto erro
start "" "%VPYW%" "%DEST%\arrancar.py"
echo.
echo Pronto. Tens o atalho "Zulito Store" no ambiente de trabalho.
pause
exit /b 0

:procurar
set "PYEXE="
set "PYARG="
py -3.12 -c "import sys" >nul 2>&1 && set "PYEXE=py" && set "PYARG=-3.12" && exit /b
py -3 -c "import sys" >nul 2>&1 && set "PYEXE=py" && set "PYARG=-3" && exit /b
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe" && exit /b
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PYEXE=python"
exit /b

:semzip
echo Primeiro extrai o zip: botao direito no zip, "Extrair tudo".
pause
exit /b 1
:sempython
echo Nao consegui instalar o Python.
echo Instala-o em python.org e volta a abrir este ficheiro.
pause
exit /b 1
:erro
echo.
echo Algo falhou. Envia-me o ficheiro que vai abrir agora.
start "" notepad "%LOG%"
pause
exit /b 1
