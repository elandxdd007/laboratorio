@echo off
rem cazacarros: doble clic para abrir el panel en el navegador.
rem La primera vez crea un entorno de Python en la carpeta .venv (la app no necesita paquetes externos)
rem y, si la base esta vacia, carga anuncios ficticios de demostracion para que veas el panel con datos.
rem Para los comandos de consola: iniciar.cmd buscar --dry-run  /  iniciar.cmd fuentes  /  iniciar.cmd --help
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Preparando por primera vez, tarda unos segundos...
  py -3 -m venv .venv 2>nul || python -m venv .venv
  if exist requirements.txt if exist ".venv\Scripts\python.exe" ".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt
)
if not exist ".venv\Scripts\python.exe" (
  echo No encontre Python 3. Instalalo desde https://www.python.org y volve a abrir este archivo.
  pause
  exit /b 1
)
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" -m cazacarros %*
pause