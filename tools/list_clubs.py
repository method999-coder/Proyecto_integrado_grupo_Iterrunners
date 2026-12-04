"""Muestra el ID y el nombre de todos los clubes. Solo consulta datos.

Requiere que la raíz del proyecto esté en PYTHONPATH para cargar la configuración de Django.
"""

import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE','iterrunners.settings')
import django
django.setup()
from users.models import Club
print(list(Club.objects.values_list('id','nombre')))
