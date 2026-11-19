@echo off
rem Arranca todo AverIA: servidor + emulador + app.
rem Uso (terminal de Android Studio):  C:\src\averia.bat

set "ADB=C:\Android\Sdk\platform-tools\adb.exe"
set "EMULADOR=Pixel_8"

rem 1. Servidor en su propia ventana
call "C:\src\lanzar_servidor.bat"

rem 2. Emulador (solo si no hay ninguno encendido)
%ADB% devices | findstr /C:"emulator-" >nul
if not errorlevel 1 goto emulador_listo
echo Encendiendo el emulador %EMULADOR%...
call flutter emulators --launch %EMULADOR%
%ADB% wait-for-device

:esperar_arranque
set "BOOT="
for /f "delims=" %%b in ('%ADB% shell getprop sys.boot_completed 2^>nul') do set "BOOT=%%b"
if "%BOOT%"=="1" goto emulador_listo
timeout /t 2 /nobreak >nul
goto esperar_arranque

:emulador_listo
echo Emulador listo.

rem 3. App
cd /d "C:\src\averIA\src\lib"
call flutter run -d emulator --android-skip-build-dependency-validation
