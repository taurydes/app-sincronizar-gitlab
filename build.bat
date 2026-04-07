@echo off
setlocal enabledelayedexpansion

:: ============================================================
:: build.bat — Compilacion de SarenSync con PyInstaller
:: Genera SarenSync.exe portable en la carpeta del proyecto
:: Compatible con Windows 10 / 11
:: ============================================================

title SarenSync — Build

echo.
echo ============================================================
echo   SarenSync — Compilacion con PyInstaller
echo ============================================================
echo.

:: ------------------------------------------------------------
:: Paso 1: Verificar que Python esta instalado
:: ------------------------------------------------------------
echo [1/6] Verificando Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo   ERROR: Python no esta instalado o no se encuentra en el PATH.
    echo   Descargalo desde https://www.python.org/downloads/
    echo   y asegurate de activar "Add Python to PATH" al instalar.
    echo.
    pause
    exit /b 1
)
for /f "tokens=*" %%V in ('python --version 2^>^&1') do echo   Encontrado: %%V
echo.

:: ------------------------------------------------------------
:: Paso 2: Verificar que pip esta disponible
:: ------------------------------------------------------------
echo [2/6] Verificando pip...
pip --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo   ERROR: pip no esta disponible.
    echo   Puedes repararlo ejecutando: python -m ensurepip --upgrade
    echo.
    pause
    exit /b 1
)
for /f "tokens=*" %%V in ('pip --version 2^>^&1') do echo   Encontrado: %%V
echo.

:: ------------------------------------------------------------
:: Paso 3: Instalar o actualizar PyInstaller
:: ------------------------------------------------------------
echo [3/6] Instalando / actualizando PyInstaller...
pip install --upgrade pyinstaller
if errorlevel 1 (
    echo.
    echo   ERROR: No se pudo instalar PyInstaller.
    echo   Verifica tu conexion a Internet o los permisos del entorno.
    echo.
    pause
    exit /b 1
)
echo.

:: ------------------------------------------------------------
:: Paso 4: Limpiar carpetas de build anteriores
:: ------------------------------------------------------------
echo [4/6] Limpiando artefactos anteriores...
if exist build\ (
    echo   Eliminando carpeta build\...
    rmdir /s /q build\
)
if exist dist\ (
    echo   Eliminando carpeta dist\...
    rmdir /s /q dist\
)
if exist SarenSync.spec (
    echo   Eliminando SarenSync.spec...
    del /f /q SarenSync.spec
)
echo   Limpieza completada.
echo.

:: ------------------------------------------------------------
:: Paso 5: Construir el comando de PyInstaller
:: ------------------------------------------------------------
echo [5/6] Preparando comando de compilacion...

:: Argumentos base obligatorios
set "PYINSTALLER_ARGS=--onefile --windowed --name SarenSync --distpath . --workpath build --specpath build"

:: Agregar icono solo si el archivo existe en la carpeta actual
if exist icon.ico (
    echo   Icono detectado: icon.ico — se incluira en el ejecutable.
    set "PYINSTALLER_ARGS=!PYINSTALLER_ARGS! --icon icon.ico"
) else (
    echo   Icono no encontrado: se compilara sin icono personalizado.
)

echo   Argumentos: !PYINSTALLER_ARGS!
echo.

:: ------------------------------------------------------------
:: Paso 6: Ejecutar PyInstaller
:: ------------------------------------------------------------
echo [6/6] Compilando SarenSync.exe...
echo ============================================================
echo.
pyinstaller !PYINSTALLER_ARGS! saren_sync.py

:: ------------------------------------------------------------
:: Verificar resultado de la compilacion
:: ------------------------------------------------------------
if errorlevel 1 (
    echo.
    echo ============================================================
    echo   ERROR: La compilacion fallo.
    echo   Revisa los mensajes de PyInstaller mostrados arriba.
    echo ============================================================
    echo.
    pause
    exit /b 1
)

:: Confirmar existencia del ejecutable final
if exist SarenSync.exe (
    echo.
    echo ============================================================
    echo   COMPILACION EXITOSA
    echo.
    echo   Ejecutable : %CD%\SarenSync.exe
    for %%F in (SarenSync.exe) do echo   Tamano     : %%~zF bytes
    echo ============================================================
    echo.
) else (
    echo.
    echo ============================================================
    echo   ADVERTENCIA: PyInstaller reporto exito pero no se encontro
    echo   SarenSync.exe en la carpeta actual.
    echo   Revisa si el archivo quedo en dist\ por alguna razon.
    echo ============================================================
    echo.
)

pause
endlocal
