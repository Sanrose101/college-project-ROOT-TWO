@echo off
chcp 1251 >nul
cd /d "%~dp0"

rem Путь к python. Если перенёс на другой комп — поправь эту строку.
set PY_EXE=C:\Users\Nout\AppData\Local\Programs\Python\Python315\python.exe

if not exist "%PY_EXE%" (
    echo Не нашёл Python:
    echo %PY_EXE%
    echo Открой этот файл блокнотом и поправь строку set PY_EXE=
    pause
    exit /b 1
)

set FLASK_APP=wsgi.py
set PYTHONIOENCODING=utf-8
"%PY_EXE%" -m flask seed
if errorlevel 1 (
    echo Не получилось залить данные. Сначала запусти 1_init_db.bat
    pause
    exit /b 1
)

echo.
echo Данные на месте. Дальше 3_start_server.bat
pause