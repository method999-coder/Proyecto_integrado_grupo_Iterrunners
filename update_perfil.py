#!/usr/bin/env python
"""Reemplaza el nombre y el apellido del primer perfil por valores fijos.

PRECAUCIÓN: MODIFICA LA BASE DE DATOS configurada en el entorno, sin pedir confirmación.
No ejecutar en producción.
Uso: python update_perfil.py
"""

import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iterrunners.settings')
django.setup()

from users.models import Perfil

# Actualiza el primer perfil.
p = Perfil.objects.first()
if p:
    print(f"Antes: nombre='{p.nombre}', apellido='{p.apellido}'")
    
    # Lo dividimos
    p.nombre = "Catalina"
    p.apellido = "Manriques Becerra"
    p.save()
    
    print(f"Después: nombre='{p.nombre}', apellido='{p.apellido}'")
    print("✅ Perfil actualizado exitosamente")
else:
    print("❌ No se encontró ningún perfil")
