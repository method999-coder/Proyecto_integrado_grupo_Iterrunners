@echo off
setlocal
cd /d "%~dp0"
title Instalador Iterrunners V2
color 0A

echo ==========================================
echo       INSTALADOR DE ITERRUNNERS V2
echo ==========================================

echo.
echo [1/11] Verificando Python...
python -c "import sys; sys.exit(0 if sys.version_info >= (3,13) else 'Se requiere Python 3.13 o superior')"
if errorlevel 1 goto error

echo.
echo [2/11] Verificando archivos del proyecto...
if not exist "manage.py" goto error
if not exist "requirements.txt" goto error
if not exist "iterrunners\settings_test.py" goto error

if not exist ".env" (
    echo ERROR: Debe crear y configurar el archivo .env
    goto error
)

echo.
echo [3/11] Creando entorno virtual...
if not exist "venv\Scripts\python.exe" (
    python -m venv venv
    if errorlevel 1 goto error
)

echo Activando entorno virtual...
call "venv\Scripts\activate.bat"
if errorlevel 1 goto error

python -c "import sys; sys.exit(0 if sys.version_info >= (3,13) else 'El entorno virtual requiere Python 3.13 o superior')"
if errorlevel 1 goto error

echo.
echo [4/11] Instalando dependencias...
python -m pip install --upgrade pip
if errorlevel 1 goto error

python -m pip install -r requirements.txt
if errorlevel 1 goto error

echo.
echo [5/11] Verificando Django con SQLite...
python manage.py check --settings=iterrunners.settings_test
if errorlevel 1 goto error

echo.
echo [6/11] Recopilando archivos estaticos...
python manage.py collectstatic --noinput
if errorlevel 1 goto error

echo.
echo [7/11] Ejecutando pruebas automatizadas...
python manage.py test --settings=iterrunners.settings_test
if errorlevel 1 goto error

echo Verificando cambios pendientes de migracion...
python manage.py makemigrations --check --dry-run --settings=iterrunners.settings_test
if errorlevel 1 goto error

echo.
echo [8/11] Verificando Django y PostgreSQL...
python manage.py check
if errorlevel 1 goto error

python manage.py shell -c "from django.db import connection; assert connection.vendor == 'postgresql', 'Se requiere PostgreSQL'; connection.ensure_connection(); print('Conexion exitosa con PostgreSQL'); print('Servidor:', connection.settings_dict['HOST']); print('Usuario:', connection.settings_dict['USER']); print('Base de datos:', connection.settings_dict['NAME'])"
if errorlevel 1 goto error

echo.
echo [9/11] Aplicando migraciones...
echo IMPORTANTE: Utilice una base de datos de evaluacion.
echo No utilice la base de datos de produccion.

choice /C SN /M "Confirma que desea aplicar las migraciones"
if errorlevel 2 goto cancelado

python manage.py migrate
if errorlevel 1 goto error

echo.
echo [10/11] Creando grupos de roles...
python manage.py shell -c "from django.contrib.auth.models import Group; roles = ['Admin', 'Profesor', 'Corredor']; results = [(nombre, Group.objects.get_or_create(name=nombre)[1]) for nombre in roles]; [print(nombre + ': ' + ('Creado correctamente' if creado else 'Ya existe')) for nombre, creado in results]"
if errorlevel 1 goto error

echo.
echo [11/11] Configurando administrador...
choice /C SN /M "Desea crear un superusuario"
if errorlevel 2 goto omitido

python manage.py createsuperuser
if errorlevel 1 goto error
echo Superusuario creado correctamente.
goto finalizar

:omitido
echo Creacion del superusuario omitida.

:finalizar
echo.
echo ==========================================
echo       INSTALACION COMPLETADA
echo ==========================================
echo.
echo [OK] Python verificado
echo [OK] Entorno virtual configurado
echo [OK] Dependencias instaladas
echo [OK] Django verificado
echo [OK] Archivos estaticos recopilados
echo [OK] Pruebas automatizadas aprobadas
echo [OK] Modelos sin cambios de migracion
echo [OK] Conexion con PostgreSQL
echo [OK] Migraciones aplicadas
echo [OK] Grupos de roles configurados
echo.
echo Iterrunners esta listo para iniciar.
echo.
echo Aplicacion: http://127.0.0.1:8000/
echo Administracion: http://127.0.0.1:8000/admin/
echo Healthcheck: http://127.0.0.1:8000/_health/
echo.

choice /C SN /M "Desea iniciar Iterrunners"
if errorlevel 2 goto salir

python manage.py runserver
if errorlevel 1 goto error
goto salir

:cancelado
echo.
echo Instalacion detenida antes de las migraciones.
pause
exit /b 0

:error
color 0C
echo.
echo ==========================================
echo       ERROR DURANTE LA INSTALACION
echo ==========================================
echo Revise el mensaje de error anterior.
pause
exit /b 1

:salir
pause
exit /b 0
