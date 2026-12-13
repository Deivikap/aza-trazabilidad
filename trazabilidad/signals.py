from datetime import timedelta

from axes.signals import user_locked_out
from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db import DatabaseError
from django.dispatch import receiver
from django.utils import timezone

from .audit import ip_de, registrar
from .models import AlertaSeguridad, EventoAuditoria
from .security import obtener_config_seguridad


@receiver(user_logged_in)
def _ok(sender, request, user, **kw):
    registrar(request, "LOGIN", "EXITO", "Usuario", user.pk, usuario=user)


@receiver(user_logged_out)
def _out(sender, request, user, **kw):
    if user:
        registrar(request, "LOGOUT", "EXITO", "Usuario", user.pk, usuario=user)


@receiver(user_login_failed)
def _fail(sender, credentials, request=None, **kw):
    # nunca se registra la contraseña
    uname = str(credentials.get("username", ""))[:64]
    registrar(request, "LOGIN", "FALLO", "Usuario", uname)
    if not uname:
        return
    try:
        max_int, min_bloq = obtener_config_seguridad()
        ventana = timezone.now() - timedelta(minutes=min_bloq)
        recientes = EventoAuditoria.objects.filter(
            accion="LOGIN", resultado="FALLO", id_registro_afectado=uname, fecha_hora__gte=ventana
        ).count()
        umbral_aviso = max(2, max_int - 1)
        if recientes >= umbral_aviso:
            abierta = AlertaSeguridad.objects.filter(
                username=uname, tipo="INTENTOS_FALLIDOS", estado="ABIERTA"
            ).first()
            if abierta:
                abierta.intentos = recientes
                abierta.ip_origen = ip_de(request)
                abierta.save(update_fields=["intentos", "ip_origen"])
            else:
                AlertaSeguridad.objects.create(
                    username=uname,
                    ip_origen=ip_de(request),
                    tipo="INTENTOS_FALLIDOS",
                    intentos=recientes,
                )
    except DatabaseError:
        return


@receiver(user_locked_out)
def _locked(sender, request=None, username=None, ip_address=None, **kw):
    uname = str(username or (request.POST.get("username", "") if request else ""))[:64]
    ip = str(ip_address or ip_de(request))[:45]
    registrar(request, "CUENTA_BLOQUEADA", "FALLO", "Usuario", uname)
    if not uname:
        return
    try:
        max_int, _ = obtener_config_seguridad()
        abierta = AlertaSeguridad.objects.filter(
            username=uname, tipo="BLOQUEO_CUENTA", estado="ABIERTA"
        ).first()
        if abierta:
            abierta.intentos = max(abierta.intentos, max_int)
            abierta.ip_origen = ip
            abierta.save(update_fields=["intentos", "ip_origen"])
        else:
            AlertaSeguridad.objects.create(
                username=uname,
                ip_origen=ip,
                tipo="BLOQUEO_CUENTA",
                intentos=max_int,
            )
    except DatabaseError:
        return
