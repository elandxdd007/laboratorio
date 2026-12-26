@echo off
rem Panel de salud de la PC: doble clic para abrirlo.
rem La primera vez crea un entorno de Python en la carpeta .venv e instala psutil.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Preparando por primera vez, puede tardar un minuto...
  py -3 -m venv .venv 2>nul || python -m venv .venv
  ".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt
)
".venv\Scripts\python.exe" -m panel.servidor %*
pause
