"""
URL configuration for iterrunners project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.views.generic import TemplateView
from django.urls import reverse_lazy, path, include
from users import views as user_views

urlpatterns = [
    # Configuración del Service Worker
    path(
        "service-worker.js",
        TemplateView.as_view(
            template_name="users/service-worker.js",
            content_type="application/javascript",
        ),
        name="service_worker",
    ),

    # Autenticación y gestión de sesiones
    path("accounts/logout/", user_views.logout_view, name="logout"),
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),

    # Solicitud de recuperación de contraseña mediante correo electrónico
    path(
        "accounts/password_reset/",
        auth_views.PasswordResetView.as_view(
            template_name="users/password_reset_form.html",
            email_template_name="users/password_reset_email.html",
            subject_template_name="users/password_reset_subject.txt",
            success_url=reverse_lazy("password_reset_done"),
        ),
        name="password_reset",
    ),

    # Confirmación del envío del correo de recuperación
    path(
        "accounts/password_reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="users/password_reset_done.html",
        ),
        name="password_reset_done",
    ),

    # Restablecimiento de contraseña mediante identificador y token
    path(
        "accounts/reset/<uidb64>/<token>/",
        user_views.IterPasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),

    # Confirmación del restablecimiento de contraseña
    path(
        "accounts/reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="users/password_reset_complete.html",
        ),
        name="password_reset_complete",
    ),

    # Panel de administración de Django
    path("admin/", admin.site.urls),

    # Rutas de las funcionalidades principales de Iterrunners
    path("", include("users.urls")),
]
