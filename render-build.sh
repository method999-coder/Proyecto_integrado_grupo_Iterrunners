#!/usr/bin/env bash

# Detener el proceso de construcción si ocurre un error.
set -e

# Instalar las dependencias del proyecto.
python -m pip install -r requirements.txt

# Recopilar los archivos estáticos para producción.
python manage.py collectstatic --noinput
