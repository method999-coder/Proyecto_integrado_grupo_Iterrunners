from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from django.utils.cache import add_never_cache_headers

from .models import Perfil


class PrivateResponseNoStoreMiddleware:
    """Evita almacenar respuestas privadas y de autenticación en la caché HTTP."""

    sensitive_prefixes = ("/accounts/", "/cambiar-password/", "/strava/", "/admin/")
    public_views = {"healthcheck", "service_worker", "admin:jsi18n"}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        match = request.resolver_match
        if request.path.startswith(settings.STATIC_URL) or (
            match and match.view_name in self.public_views
        ):
            return response

        # Estas rutas requieren protección incluso si el usuario ya cerró sesión.
        if request.path_info.startswith(self.sensitive_prefixes) or request.user.is_authenticated:
            add_never_cache_headers(response)
        return response


class UpdateLastSeenMiddleware:
    """Actualiza la última actividad del usuario autenticado como máximo cada cinco minutos."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return response

        now = timezone.now()
        cutoff = now - timedelta(minutes=5)

        Perfil.objects.filter(usuario_id=user.id).filter(
            Q(last_seen__isnull=True) | Q(last_seen__lt=cutoff)
        ).update(last_seen=now)

        return response
