
from django import forms
from django.core.exceptions import ValidationError
from .models import CarreraManual, Perfil, Grupo, Ritmo, EntrenamientoDiario, EntrenamientoRecurso
from django.contrib.auth.models import User


def _resolve_form_user_club(user):
    """
    Obtiene el club del usuario desde su perfil o grupo.
    Se usa para filtrar formularios según el club del usuario.
    
    Args:
        user: Instancia de User de Django.
    Returns:
        Club or None: Club del usuario o None.
    """
    try:
        perfil = getattr(user, "perfil", None)
        if perfil:
            if getattr(perfil, "club", None):
                return perfil.club
            grupo = getattr(perfil, "grupo", None)
            if grupo and getattr(grupo, "club", None):
                return grupo.club
    except Exception:
        return None
    return None


def _scope_grupo_field(form, user=None, user_club=None):
    """
    Filtra el campo 'grupo' del formulario según el club del usuario.
    Los superusers ven todos los grupos, los demás solo los de su club.
    
    Args:
        form: Instancia del formulario Django.
        user: Instancia de User de Django.
        user_club: Club del usuario (opcional, se resuelve si no se pasa).
    """
    if user_club is None and user is not None:
        user_club = _resolve_form_user_club(user)

    if user_club:
        form.fields["grupo"].queryset = Grupo.objects.filter(club=user_club).order_by("nombre")
    elif user is not None and user.is_superuser:
        form.fields["grupo"].queryset = Grupo.objects.select_related("club").order_by("nombre")
    else:
        form.fields["grupo"].queryset = Grupo.objects.none()


class CarreraManualForm(forms.ModelForm):
    """Formulario para agregar/editar carreras manuales del corredor."""
    class Meta:
        model = CarreraManual
        fields = ["fecha", "distancia_m", "tiempo"]
        widgets = {
            "fecha": forms.DateInput(attrs={"type": "date", "onclick": "if (this.showPicker) this.showPicker()"}, format="%Y-%m-%d"),
            "tiempo": forms.TextInput(attrs={"placeholder": "mm:ss o hh:mm:ss"}),
        }


class CrearCorredorForm(forms.Form):
    """
    Formulario para crear un nuevo corredor.
    Incluye validación de username único y filtro de grupos por club.
    """
    username = forms.CharField(max_length=150, label="Nombre de usuario")
    first_name = forms.CharField(max_length=150, required=False, label="Nombre")
    last_name = forms.CharField(max_length=150, required=False, label="Apellido")
    fecha_nacimiento = forms.DateField(
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date", "onclick": "if (this.showPicker) this.showPicker()"}, format="%Y-%m-%d"),
        label="Fecha de nacimiento",
    )
    email = forms.EmailField(required=False, label="Correo")
    grupo = forms.ModelChoiceField(queryset=Grupo.objects.all(), required=False, label="Grupo")
    meta_actual = forms.CharField(max_length=200, required=False, label="Meta actual")
    mejor_marca = forms.CharField(max_length=200, required=False, label="Mejor marca")
    modalidad_ritmo = forms.ChoiceField(
        choices=Perfil.MODALIDAD_RITMO_CHOICES,
        required=True,
        label="Modalidad de ritmos",
        initial="runners",
    )

    def clean_username(self):
        """Valida que el username no esté ya registrado."""
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("Ese nombre de usuario ya existe.")
        return username

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        user_club = kwargs.pop("user_club", None)
        super().__init__(*args, **kwargs)
        _scope_grupo_field(self, user=user, user_club=user_club)


class EditarCorredorForm(forms.Form):
    """Formulario para editar datos de un corredor existente."""
    first_name = forms.CharField(max_length=150, required=False, label="Nombre")
    last_name = forms.CharField(max_length=150, required=False, label="Apellido")
    fecha_nacimiento = forms.DateField(
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date", "onclick": "if (this.showPicker) this.showPicker()"}, format="%Y-%m-%d"),
        label="Fecha de nacimiento",
    )
    email = forms.EmailField(required=False, label="Correo")
    grupo = forms.ModelChoiceField(queryset=Grupo.objects.all(), required=False, label="Grupo")
    meta_actual = forms.CharField(max_length=200, required=False, label="Meta actual")
    mejor_marca = forms.CharField(max_length=200, required=False, label="Mejor marca")
    modalidad_ritmo = forms.ChoiceField(
        choices=Perfil.MODALIDAD_RITMO_CHOICES,
        required=True,
        label="Modalidad de ritmos",
    )

    def __init__(self, *args, **kwargs):
        user = kwargs.pop("user", None)
        user_club = kwargs.pop("user_club", None)
        super().__init__(*args, **kwargs)
        _scope_grupo_field(self, user=user, user_club=user_club)


MENSAJE_CARACTERES_RITMO = "El ritmo no puede contener letras ni signos negativos."
SIGNOS_NEGATIVOS_RITMO = "-−﹣－"


def validar_caracteres_ritmo(valor):
    """Rechaza un ritmo con letras o signos negativos mediante ValidationError."""
    if any(caracter.isalpha() or caracter in SIGNOS_NEGATIVOS_RITMO for caracter in valor):
        raise ValidationError(MENSAJE_CARACTERES_RITMO, code="caracteres_ritmo")


class RitmoForm(forms.ModelForm):
    """Formulario para crear/editar controles de ritmo del corredor."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # El campo de fecha usa YYYY-MM-DD tanto para mostrar como para leer el valor.
        self.fields["fecha"].input_formats = ["%Y-%m-%d"]
        if self.instance.pk is not None:
            # Conserva los datos que el formulario no muestra para esta modalidad.
            if self.instance.tipo == "trail":
                campos_ocultos = ("paso_vo2max", "vo2max", "can_min", "can_max")
            else:
                campos_ocultos = ("fc_maxima_ppm",)
            for nombre in campos_ocultos:
                del self.fields[nombre]

        signos_escapados = SIGNOS_NEGATIVOS_RITMO.replace("-", r"\-")
        for nombre, campo in self.fields.items():
            if nombre == "paso_vo2max" or nombre.endswith(("_min", "_max")):
                campo.validators.append(validar_caracteres_ritmo)
                campo.widget.attrs.update({
                    "pattern": rf"[^\p{{L}}{signos_escapados}]*",
                    "title": MENSAJE_CARACTERES_RITMO,
                })

    class Meta:
        model = Ritmo
        exclude = ("usuario", "creado_en", "tipo")
        widgets = {
            "fecha": forms.DateInput(attrs={"type": "date", "onclick": "if (this.showPicker) this.showPicker()"}, format="%Y-%m-%d"),
        }


def _normalizar_nombre_grupo(nombre):
    return " ".join(nombre.split()).casefold()


class GrupoForm(forms.ModelForm):
    """Formulario para crear/editar grupos de entrenamiento."""

    def __init__(self, *args, club=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.club = club

    def clean(self):
        datos = super().clean()
        nombre = datos.get("nombre")
        club = datos.get("club") if "club" in self.fields else self.club
        if not nombre or club is None:
            return datos

        clave = _normalizar_nombre_grupo(nombre)
        if self.instance.pk is not None and club.pk == self.instance.club_id:
            if clave == _normalizar_nombre_grupo(self.instance.nombre):
                return datos

        nombres = Grupo.objects.filter(club=club).exclude(pk=self.instance.pk).values_list("nombre", flat=True)
        if any(_normalizar_nombre_grupo(existente) == clave for existente in nombres.iterator()):
            self.add_error("nombre", "Ya existe un grupo con este nombre en el club")
        return datos

    class Meta:
        model = Grupo
        fields = ["nombre", "descripcion"]
        widgets = {
            "nombre": forms.TextInput(attrs={"placeholder": "Ej: 10K, 5K, Intermedio"}),
            "descripcion": forms.Textarea(attrs={"rows": 3, "placeholder": "Descripción opcional del grupo"}),
        }


class GrupoAdminForm(GrupoForm):
    class Meta(GrupoForm.Meta):
        fields = ["nombre", "descripcion", "club"]
        widgets = {}


class EntrenamientoDiarioForm(forms.ModelForm):
    """Formulario para crear/editar entrenamientos diarios del calendario."""
    class Meta:
        model = EntrenamientoDiario
        fields = ["modalidad", "tipo", "titulo", "descripcion"]
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 4}),
        }


class EntrenamientoRecursoForm(forms.ModelForm):
    """Formulario para agregar recursos (links, videos) a un entrenamiento."""
    class Meta:
        model = EntrenamientoRecurso
        fields = ["titulo", "url", "tipo", "orden"]
        widgets = {
            "titulo": forms.TextInput(attrs={"placeholder": "Ej: CORE 12 min - Estabilidad"}),
            "url": forms.URLInput(attrs={"placeholder": "https://drive.google.com/..."}),
            "orden": forms.NumberInput(attrs={"min": "1"}),
        }
