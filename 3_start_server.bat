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

echo Сайт: http://127.0.0.1:5000
echo Только этот компьютер. С других по сети не зайти.
echo Окно не закрывай. Остановить: Ctrl+C
echo.

set FLASK_APP=wsgi.py
set PYTHONIOENCODING=utf-8
"%PY_EXE%" wsgi.py
pause