from django.contrib import admin
from django.contrib import messages
from django.db import transaction
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import User
from django.utils.translation import gettext_lazy as _
from .forms import GrupoAdminForm
from .models import CumplimientoEntrenamiento, EntrenamientoDiario, Grupo, Perfil, Ritmo, Club


class NeverLoggedInFilter(admin.SimpleListFilter):
    """Filtra usuarios según si alguna vez iniciaron sesión (last_login vacío o no)."""

    title = _("nunca inició sesión")
    parameter_name = "never_logged_in"

    def lookups(self, request, model_admin):
        return (
            ("yes", _("Sí")),
            ("no", _("No")),
        )

    def queryset(self, request, queryset):
        value = self.value()
        if value == "yes":
            return queryset.filter(last_login__isnull=True)
        if value == "no":
            return queryset.filter(last_login__isnull=False)
        return queryset


class PerfilInline(admin.StackedInline):
    """Permite editar el perfil dentro del formulario de su usuario, sin opción de eliminarlo."""

    model = Perfil
    can_delete = False
    verbose_name_plural = "Perfil"
    fk_name = "usuario"
    fields = ("nombre", "apellido", "rol", "club", "grupo", "must_change_password")
    extra = 0


class CustomUserAdmin(DjangoUserAdmin):
    """Amplía el panel de usuarios con el último acceso, el filtro de inicio de sesión y el perfil."""

    list_display = DjangoUserAdmin.list_display + ("last_login",)
    list_filter = DjangoUserAdmin.list_filter + (NeverLoggedInFilter,)
    inlines = (PerfilInline,)


try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass

admin.site.register(User, CustomUserAdmin)


@admin.register(Grupo)
class GrupoAdmin(admin.ModelAdmin):
    """Administra los grupos. Solo el superusuario ve todos; los demás ven los de su club."""

    form = GrupoAdminForm
    list_display = ("nombre", "descripcion", "club")
    search_fields = ("nombre",)
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        try:
            user_club = request.user.perfil.club
        except Exception:
            return qs.none()
        if not user_club:
            return qs.none()
        return qs.filter(club=user_club)


@admin.register(Club)
class ClubAdmin(admin.ModelAdmin):
    """Administra los clubes y permite buscarlos por nombre."""

    list_display = ("nombre", "descripcion", "creado_en")
    search_fields = ("nombre",)


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    """Administra los perfiles. Solo el superusuario ve todos; los demás ven los de su club."""

    list_display = ("nombre", "usuario", "rol", "club", "grupo", "must_change_password")
    list_filter = ("rol", "club", "grupo", "must_change_password")
    search_fields = ("nombre", "usuario__username", "usuario__first_name", "usuario__last_name")
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        try:
            user_club = request.user.perfil.club
        except Exception:
            return qs.none()
        if not user_club:
            return qs.none()
        return qs.filter(club=user_club)


@admin.register(Ritmo)
class RitmoAdmin(admin.ModelAdmin):
    """Administra los ritmos de entrenamiento por usuario y fecha."""

    list_display = ("usuario", "fecha")
    list_filter = ("fecha",)
    search_fields = ("usuario__username",)


@admin.register(EntrenamientoDiario)
class EntrenamientoDiarioAdmin(admin.ModelAdmin):
    """Administra los entrenamientos planificados, ordenados por fecha."""

    list_display = ("grupo", "fecha", "tipo", "titulo")
    list_filter = ("grupo", "tipo", "fecha")
    search_fields = ("grupo__nombre", "titulo", "descripcion")
    ordering = ("fecha",)


@admin.register(CumplimientoEntrenamiento)
class CumplimientoEntrenamientoAdmin(admin.ModelAdmin):
    """Administra los registros de cumplimiento, con los más recientes primero."""

    list_display = ("perfil", "entrenamiento", "fecha", "realizada", "realizada_at", "comentario")
    list_filter = ("realizada", "fecha", "entrenamiento__grupo")
    search_fields = ("perfil__nombre", "perfil__usuario__username", "entrenamiento__titulo", "comentario")
    ordering = ("-fecha", "-updated_at")


