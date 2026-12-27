@echo off
rem Arma dist\cazacarros.exe (un solo archivo) con PyInstaller.
rem PyInstaller se instala SOLO en el .venv de esta carpeta, desde PyPI; la app en si no lo usa.
rem El .exe no se sube a git (dist\ y build\ estan en .gitignore).
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv 2>nul || python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
  echo No encontre Python 3. Instalalo desde https://www.python.org
  exit /b 1
)
echo Instalando/actualizando PyInstaller en .venv...
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pyinstaller || goto :error

set "RAIZ=%~dp0"
set "DATOS="
if exist "%RAIZ%cazacarros\datos" set DATOS=--add-data "%RAIZ%cazacarros\datos;cazacarros\datos"
set "EJEMPLO="
if exist "%RAIZ%config.ejemplo.toml" set EJEMPLO=--add-data "%RAIZ%config.ejemplo.toml;."

echo Armando dist\cazacarros.exe...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --console --name cazacarros ^
  --paths "%RAIZ%." --specpath "%RAIZ%build" --workpath "%RAIZ%build" --distpath "%RAIZ%dist" ^
  --collect-submodules cazacarros ^
  --add-data "%RAIZ%cazacarros\salidas\panel\pagina.html;cazacarros\salidas\panel" ^
  --add-data "%RAIZ%cazacarros\salidas\demo;cazacarros\salidas\demo" ^
  %DATOS% %EJEMPLO% ^
  "%RAIZ%cazacarros\__main__.py" || goto :error

echo.
echo Listo: dist\cazacarros.exe
echo Doble clic para abrir el panel. Tu config.toml y tu .env van en la misma carpeta que el .exe;
echo la base (cazacarros.db) se crea ahi tambien.
exit /b 0

:error
echo.
echo No se pudo armar el ejecutable. Usa iniciar.cmd, que hace lo mismo sin .exe.
exit /b 1