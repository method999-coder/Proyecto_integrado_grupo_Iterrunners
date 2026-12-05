"""Genera un resumen en JSON para revisar la consistencia de actividades y cumplimientos.

Incluye totales, perfiles sin grupo con actividades de Strava, cumplimientos cuyo grupo
no coincide con el del perfil y los perfiles con más actividades. Solo consulta datos.
Uso: python tools/analyze_activities.py
"""

import os, django, json, sys
# Añade la raíz del proyecto a sys.path para cargar los ajustes de Django.
if '__file__' in globals():
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
else:
    # Usa el directorio actual si manage.py shell no define __file__.
    project_root = os.path.abspath(os.path.join(os.getcwd(), ''))
if project_root not in sys.path:
    sys.path.insert(0, project_root)
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'iterrunners.settings')
django.setup()
from django.db.models import Count
from users.models import CumplimientoEntrenamiento, EntrenamientoDiario, Perfil, Grupo, StravaActividad

out = {}
out['counts'] = {
    'cumplimientos_total': CumplimientoEntrenamiento.objects.count(),
    'entrenamientos_total': EntrenamientoDiario.objects.count(),
    'grupos_total': Grupo.objects.count(),
}

# Perfiles sin grupo pero con actividades Strava
perfiles_no_grupo = []
qs = Perfil.objects.filter(grupo__isnull=True).annotate(strava_count=Count('strava_actividades')).filter(strava_count__gt=0)[:100]
for p in qs:
    perfiles_no_grupo.append({'perfil_id': p.id, 'nombre': p.nombre, 'apellido': p.apellido, 'strava_count': p.strava_count})
out['perfiles_no_grupo_con_strava'] = perfiles_no_grupo

# Discrepancias: cumplimiento.entrenamiento.grupo != perfil.grupo
mismatches = []
cc = CumplimientoEntrenamiento.objects.select_related('entrenamiento__grupo', 'perfil__grupo').all()[:1000]
for c in cc:
    try:
        ent_grupo_id = c.entrenamiento.grupo_id
    except Exception:
        ent_grupo_id = None
    perfil_grupo_id = getattr(c.perfil, 'grupo_id', None)
    if ent_grupo_id != perfil_grupo_id:
        mismatches.append({
            'cumplimiento_id': c.id,
            'perfil_id': c.perfil_id,
            'perfil_grupo_id': perfil_grupo_id,
            'entrenamiento_id': c.entrenamiento_id,
            'entrenamiento_grupo_id': ent_grupo_id,
            'fecha': str(c.fecha),
        })
    if len(mismatches) >= 50:
        break
out['mismatches_sample'] = mismatches

# Lista los perfiles con más actividades guardadas.
sa = list(StravaActividad.objects.values('perfil_id').annotate(count=Count('id')).order_by('-count')[:20])
out['strava_counts_top'] = sa

print(json.dumps(out, ensure_ascii=False, indent=2))
