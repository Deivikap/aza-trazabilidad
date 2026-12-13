from django.conf import settings
from django.db import DatabaseError

from .roles import ADMIN, OPERADOR, SUPERVISOR, role_of
from .security import obtener_config_seguridad


def rol(request):
    r = role_of(request.user) if hasattr(request, "user") else None
    max_int, min_bloq = obtener_config_seguridad()
    alertas_seg = 0
    if r in (ADMIN, SUPERVISOR):
        try:
            from .models import AlertaSeguridad
            alertas_seg = AlertaSeguridad.objects.filter(estado="ABIERTA").count()
        except DatabaseError:
            alertas_seg = 0
    return {
        "rol": r,
        "es_admin": r == ADMIN,
        "es_supervisor": r == SUPERVISOR,
        "es_operador": r == OPERADOR,
        "max_intentos_login": max_int,
        "minutos_bloqueo": min_bloq,
        "alertas_seg_abiertas": alertas_seg,
        "app_version": getattr(settings, "APP_VERSION", "v4.0.0"),
        "app_autor": getattr(settings, "APP_AUTOR", "David Matías González Soto"),
    }
