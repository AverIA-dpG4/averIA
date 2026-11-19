@echo off
rem Abre el servidor de AverIA en su propia ventana y vuelve enseguida.
rem Si ya esta encendido (puerto 8002 ocupado), no abre otro.
netstat -ano | findstr /C:"127.0.0.1:8002" | findstr /C:"LISTENING" >nul
if errorlevel 1 (
    start "Servidor AverIA" "C:\src\Arrancar servidor AverIA.bat"
    echo Servidor arrancando en otra ventana...
) else (
    echo El servidor ya estaba encendido.
)
exit /b 0
