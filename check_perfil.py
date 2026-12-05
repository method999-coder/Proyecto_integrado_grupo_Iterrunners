#!/usr/bin/env python
"""Muestra el nombre y el apellido del primer perfil para revisar cómo están guardados.

Solo consulta datos, en la base configurada en el entorno.
Uso: python check_perfil.py
"""

import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iterrunners.settings')
django.setup()

from users.models import Perfil

p = Perfil.objects.first()
print(f"nombre=[{p.nombre}]")
print(f"apellido=[{p.apellido}]")
print(f"len(apellido)={len(p.apellido)}")
print(f"repr(apellido)={repr(p.apellido)}")
