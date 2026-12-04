from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import Perfil, Club

@receiver(post_save, sender=User)
def crear_perfil(sender, instance, created, **kwargs):
    """Crea el perfil de cada usuario nuevo con su nombre de usuario y rol.

    Si el perfil queda sin club, le asigna el último club creado, si existe alguno.
    """
    if created:
        perfil, _ = Perfil.objects.get_or_create(
            usuario=instance,
            defaults={
                "nombre": instance.username,
                "rol": Perfil.role_from_user(instance),
            }
        )
        # Si el perfil carece de club, asigna el último club creado.
        if not perfil.club:
            default_club = Club.objects.order_by("-id").first()
            if default_club:
                perfil.club = default_club
                perfil.save()
