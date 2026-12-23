@echo off
chcp 1251 >nul
cd /d "%~dp0"

rem Путь к python. Если перенёс на другой комп — поправь эту строку.
rem Подробно в файле ЕСЛИ_ДРУГОЙ_ПК.txt
set PY_EXE=C:\Users\Nout\AppData\Local\Programs\Python\Python315\python.exe

if not exist "%PY_EXE%" (
    echo Не нашёл Python:
    echo %PY_EXE%
    echo Открой этот файл блокнотом и поправь строку set PY_EXE=
    pause
    exit /b 1
)

echo Python: %PY_EXE%
echo.

echo [1/3] Ставлю библиотеки...
"%PY_EXE%" -m pip install -r requirements.txt
if errorlevel 1 (
    echo Не получилось поставить библиотеки.
    pause
    exit /b 1
)

echo.
echo [2/3] Создаю базу root_two...
set FLASK_APP=wsgi.py
set PYTHONIOENCODING=utf-8
"%PY_EXE%" -m flask create_db
if errorlevel 1 (
    echo.
    echo База не создалась.
    echo Проверь файл .env: пароль DB_PASSWORD и что PostgreSQL запущен.
    pause
    exit /b 1
)

echo.
echo [3/3] Создаю таблицы. Старые данные в этой базе сотрутся.
"%PY_EXE%" -m flask recreate_tables
if errorlevel 1 (
    echo Таблицы не создались. Смотри пароль в .env и что база root_two есть.
    pause
    exit /b 1
)

echo.
echo Готово. Дальше запусти 2_seed_db.bat
pause