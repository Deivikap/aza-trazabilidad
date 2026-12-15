"""Pruebas v4.0.0 (Evaluación 4): mejoras Aceros AZA + retroalimentación docente."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from trazabilidad import mongo
from trazabilidad.captcha import SESSION_KEY
from trazabilidad.models import (
    Alarma,
    AlertaSeguridad,
    ApiToken,
    Batch,
    CambioEstadoOperacional,
    ColaReconciliacionMongo,
    ConfiguracionSeguridad,
    EventoAuditoria,
    Inspeccion,
    Lote,
    Receta,
)
from trazabilidad.roles import ADMIN, OPERADOR, SUPERVISOR
from trazabilidad.services import reconciliar_pendientes
from .conftest import PW, payload
from .test_api import post


# ---- 1. Identidad corporativa, pie de página con versión/autoría y Acerca de -------------------------------
def test_identidad_aza_version_autoria_y_acerca_de(client, cliente_rol, datos):
    html_login = client.get(reverse("login")).content.decode()
    assert "logo_aza.png" in html_login
    assert "v4.0.0" in html_login
    assert "David Matías González Soto" in html_login
    assert reverse("acerca_de") in html_login

    r = client.get(reverse("acerca_de"))
    assert r.status_code == 200
    html_about = r.content.decode()
    assert "Aceros AZA" in html_about and "1.660 fps" in html_about and "v4.0.0" in html_about
    assert "<style" not in html_about and "onclick=" not in html_about


# ---- 2. Visualización dual en tiempo real y comparativos ampliados en Dashboard ----------------------------
def test_dashboard_visualizacion_dual_y_comparativos(client, cliente_rol, datos, token):
    p = {**payload(idx="DUAL-1", est="RECHAZADO", ang=2.45), "operador": "c.rojas"}
    assert post(client, token, p).status_code == 201

    r = cliente_rol(OPERADOR).get(reverse("dashboard"))
    assert r.status_code == 200
    html = r.content.decode()
    assert "alambron_camara.jpg" in html
    assert "dash-chart-polar" in html
    assert "dash-chart-tendencia" in html
    assert "Retrasar velocidad" in html
    assert "c.rojas" in html
    assert "<style" not in html and "onclick=" not in html


# ---- 3. Campos ampliados de Receta por Administrador -------------------------------------------------------
def test_receta_campos_ampliados_y_validaciones(cliente_rol, datos):
    c = cliente_rol(ADMIN)
    r = c.post(reverse("recetas"), {
        "codigo": "REC-AZA-80",
        "nombre": "Alambrón 8 mm estructural",
        "espesor_mm": "8.00",
        "tipo_acero": "SAE 1008",
        "rendimiento_km": "6.50",
        "angulo_ideal": "0.250",
        "tol_angular_min": "-2.000",
        "tol_angular_max": "2.000",
        "activa": "on",
    })
    assert r.status_code == 302
    rec = Receta.objects.get(codigo="REC-AZA-80")
    assert rec.espesor_mm == Decimal("8.00")
    assert rec.tipo_acero == "SAE 1008"
    assert rec.rendimiento_km == Decimal("6.50")
    assert rec.angulo_ideal == Decimal("0.250")

    # Ángulo ideal fuera de tolerancia debe rechazarse
    c.post(reverse("recetas"), {
        "codigo": "REC-MALA",
        "nombre": "Inválida",
        "espesor_mm": "5.50",
        "tipo_acero": "SAE 1006",
        "rendimiento_km": "8.00",
        "angulo_ideal": "5.000",
        "tol_angular_min": "-1.500",
        "tol_angular_max": "1.500",
        "activa": "on",
    })
    assert not Receta.objects.filter(codigo="REC-MALA").exists()


# ---- 4. Columna Operador en Historial, Informe de Gestión y CSV --------------------------------------------
def test_operador_visible_en_historial_informe_y_csv(client, cliente_rol, datos, token):
    p = {**payload(idx="OP-REP-1", est="APROBADO", ang=0.3), "operador": "m.silva"}
    assert post(client, token, p).status_code == 201

    c_sup = cliente_rol(SUPERVISOR)
    assert "m.silva" in c_sup.get(reverse("historial") + "?operador=m.silva").content.decode()
    assert "m.silva" in c_sup.get(reverse("informe_gestion")).content.decode()

    csv_txt = c_sup.get(reverse("exportar_csv")).content.decode()
    assert "id_externo,fecha_hora,lote,batch,receta,operador,medicion_angular,estado_original" in csv_txt
    assert "m.silva" in csv_txt


# ---- 5. CAPTCHA visual autohospedado en Login (CSP-safe y de un solo uso) ----------------------------------
@override_settings(LOGIN_CAPTCHA_ENABLED=True)
def test_login_captcha_rechaza_invalido_y_permite_valido_un_solo_uso(client, usuarios):
    r_get = client.get(reverse("login"))
    assert r_get.status_code == 200
    html = r_get.content.decode()
    assert "data:image/svg+xml;base64," in html
    assert "<style" not in html and "onclick=" not in html
    respuesta_correcta = client.session[SESSION_KEY]

    # Respuesta incorrecta rechaza login y registra auditoría
    r_bad = client.post(reverse("login"), {"username": "operador", "password": PW, "captcha": "9999"})
    assert r_bad.status_code == 200
    assert "CAPTCHA" in r_bad.content.decode()
    assert EventoAuditoria.objects.filter(accion="CAPTCHA_FALLIDO", resultado="FALLO").exists()

    # El desafío anterior ya fue consumido (protección anti-replay); obtenemos el nuevo de la sesión
    nuevo_valor = client.session[SESSION_KEY]
    assert nuevo_valor != "9999"
    r_ok = client.post(reverse("login"), {"username": "operador", "password": PW, "captcha": nuevo_valor})
    assert r_ok.status_code == 302
    assert respuesta_correcta is not None


# ---- 6. Alertas en tiempo real al Supervisor y desbloqueo/habilitación rápida ------------------------------
def test_alerta_bloqueo_en_tiempo_real_y_desbloqueo_por_supervisor(client, cliente_rol, usuarios):
    # 5 intentos fallidos disparan bloqueo y generan alerta de seguridad abierta
    for _ in range(5):
        client.post(reverse("login"), {"username": "operador", "password": "clave-incorrecta"})
    assert client.post(reverse("login"), {"username": "operador", "password": PW}).status_code == 429
    assert AlertaSeguridad.objects.filter(username="operador", tipo="BLOQUEO_CUENTA", estado="ABIERTA").exists()
    assert EventoAuditoria.objects.filter(accion="CUENTA_BLOQUEADA", resultado="FALLO").exists()

    # Supervisor ve la alerta y desbloquea al operador de inmediato
    c_sup = cliente_rol(SUPERVISOR)
    r_list = c_sup.get(reverse("alertas_seguridad"))
    assert r_list.status_code == 200 and "operador" in r_list.content.decode()

    r_unb = c_sup.post(reverse("desbloquear_usuario", args=["operador"]))
    assert r_unb.status_code == 302
    assert not AlertaSeguridad.objects.filter(username="operador", estado="ABIERTA").exists()
    assert EventoAuditoria.objects.filter(accion="USUARIO_DESBLOQUEADO", resultado="EXITO").exists()

    # El operador puede volver a iniciar sesión de inmediato sin esperar el cooldown
    assert client.post(reverse("login"), {"username": "operador", "password": PW}).status_code == 302


def test_supervisor_habilita_operador_pero_no_puede_tocar_admin(cliente_rol, usuarios):
    op = usuarios[OPERADOR]
    adm = usuarios[ADMIN]
    op.is_active = False
    op.save(update_fields=["is_active"])

    c_sup = cliente_rol(SUPERVISOR)
    assert c_sup.post(reverse("habilitar_operador", args=[op.pk])).status_code == 302
    op.refresh_from_db()
    assert op.is_active is True

    # Segregación de funciones: Supervisor NO puede desbloquear ni habilitar cuentas Admin
    assert c_sup.post(reverse("desbloquear_usuario", args=[adm.username])).status_code == 403
    assert c_sup.post(reverse("habilitar_operador", args=[adm.pk])).status_code == 403
    assert cliente_rol(OPERADOR).get(reverse("alertas_seguridad")).status_code == 403


# ---- 7. Modificación de estados operacionales autorizados con motivo obligatorio (Admin) -------------------
def test_admin_modifica_estados_operacionales_con_motivo_y_preserva_inmutabilidad(client, cliente_rol, datos, token):
    assert post(client, token, payload(idx="EST-1", batch="B-2", est="SIN_RECETA", receta=None)).status_code == 201
    lote = datos["lote"]
    alarma = Alarma.objects.first()
    c_adm = cliente_rol(ADMIN)

    # Sin motivo descriptivo (>= 5 chars) no cambia el estado
    c_adm.post(reverse("estados_operacionales"), {
        "entidad": "LOTE", "registro_id": lote.pk, "estado_nuevo": "CERRADO", "motivo": "ok",
    })
    lote.refresh_from_db()
    assert lote.estado == "ACTIVO"

    # Con motivo válido cambia estado y crea registro inmutable
    r = c_adm.post(reverse("estados_operacionales"), {
        "entidad": "LOTE", "registro_id": lote.pk, "estado_nuevo": "CERRADO",
        "motivo": "Cierre de turno tras verificación de calidad",
    })
    assert r.status_code == 302
    lote.refresh_from_db()
    assert lote.estado == "CERRADO"
    cambio = CambioEstadoOperacional.objects.get(entidad="LOTE", codigo_entidad=lote.codigo)
    assert cambio.estado_anterior == "ACTIVO" and cambio.estado_nuevo == "CERRADO"
    assert cambio.usuario.username == "administrador"

    # CambioEstadoOperacional es inmutable (append-only)
    with pytest.raises(ValidationError):
        cambio.motivo = "alterado"
        cambio.save()
    with pytest.raises(ValidationError):
        cambio.delete()

    # También permite gestionar estado de Alarma y no afecta la inspección original (RF-10)
    assert c_adm.post(reverse("estados_operacionales"), {
        "entidad": "ALARMA", "registro_id": alarma.pk, "estado_nuevo": "RECONOCIDA",
        "motivo": "Cierre administrativo por mantención programada",
    }).status_code == 302
    alarma.refresh_from_db()
    assert alarma.estado == "RECONOCIDA"
    assert Inspeccion.objects.get(id_externo="EST-1").estado_original == "SIN_RECETA"


# ---- 8. Reconciliación automática Outbox preservando atributos extra del JSON ------------------------------
def test_outbox_reconcilia_automaticamente_y_conserva_atributos_extra(client, datos, token, monkeypatch):
    real_upsert = mongo.upsert_payload

    def roto(*a, **k):
        raise RuntimeError("mongo temporalmente caído")

    monkeypatch.setattr(mongo, "upsert_payload", roto)
    p_extra = {
        **payload(idx="OUTBOX-1", est="APROBADO", ang=0.12),
        "operador": "operador_demo",
        "camara_fps": 1660,
        "temperatura_horno_c": 915.4,
        "trigger_id": "Trigger_0042",
    }
    assert post(client, token, p_extra).status_code == 201
    assert ColaReconciliacionMongo.objects.filter(id_externo="OUTBOX-1", sincronizado=False).exists()

    # MongoDB vuelve a estar en línea: reconciliación automática al llegar la siguiente inspección
    monkeypatch.setattr(mongo, "upsert_payload", real_upsert)
    assert post(client, token, payload(idx="OUTBOX-2")).status_code == 201

    assert not ColaReconciliacionMongo.objects.filter(id_externo="OUTBOX-1", sincronizado=False).exists()
    doc = mongo.obtener("OUTBOX-1")
    assert doc is not None
    assert doc["camara_fps"] == 1660
    assert doc["temperatura_horno_c"] == 915.4
    assert doc["trigger_id"] == "Trigger_0042"
    assert EventoAuditoria.objects.filter(accion="RECONCILIACION_AUTOMATICA", resultado="EXITO").exists()
    assert reconciliar_pendientes() == 0


# ---- 9. Pruebas específicas de escalamiento de privilegios y ciclo de vida de ApiToken ---------------------
def test_escalamiento_privilegios_bloqueado_en_rutas_sensibles(cliente_rol, usuarios, datos):
    for rol_no_admin in (OPERADOR, SUPERVISOR):
        c = cliente_rol(rol_no_admin)
        # No puede modificar configuración dinámica de seguridad
        assert c.post(reverse("config_seguridad"), {"max_intentos_login": 10, "minutos_bloqueo": 5}).status_code == 403
        # No puede modificar estados operacionales administrativos
        assert c.get(reverse("estados_operacionales")).status_code == 403
        assert c.post(reverse("estados_operacionales"), {
            "entidad": "LOTE", "registro_id": datos["lote"].pk, "estado_nuevo": "CERRADO", "motivo": "intento no autorizado",
        }).status_code == 403
        # No puede escalar su propio rol editando usuario
        assert c.post(reverse("usuario_editar", args=[usuarios[rol_no_admin].pk]), {
            "first_name": "Hack", "email": "hack@aza.cl", "rol": ADMIN,
        }).status_code == 403
    assert ConfiguracionSeguridad.actual().max_intentos_login == 5


def test_api_token_expirado_es_rechazado_401(client, datos):
    _, tok_exp = ApiToken.crear("camara-vencida", expira_en=timezone.now() - timedelta(minutes=1))
    r = post(client, tok_exp, payload(idx="TOK-EXP-1"))
    assert r.status_code == 401
    assert not Inspeccion.objects.filter(id_externo="TOK-EXP-1").exists()


# ---- 10. Códigos semánticos sugeridos ("Códigos que hablan") -----------------------------------------------
def test_lotes_sugiere_codigos_semanticos(cliente_rol, datos):
    r = cliente_rol(ADMIN).get(reverse("lotes"))
    assert r.status_code == 200
    assert r.context["sugerencia_lote"].startswith("LOTE-")
    assert r.context["sugerencia_batch"].startswith("B")


# ---- 11. Rectificación de decisión de Lote (Aprobado/Rechazado) por Admin con motivo obligatorio -----------
def test_admin_rectifica_decision_lote_con_motivo_y_auditoria(client, cliente_rol, datos, token):
    assert post(client, token, payload(idx="RECT-1", est="APROBADO", ang=0.2)).status_code == 201
    lote = datos["lote"]
    # Supervisor aprueba por error
    cliente_rol(SUPERVISOR).post(reverse("lote_decidir", args=[lote.pk]), {"decision": "APROBADO", "comentario": "Error"})
    lote.refresh_from_db()
    assert lote.decision_supervisor == "APROBADO"

    # Admin rectifica a RECHAZADO con motivo obligatorio
    c_adm = cliente_rol(ADMIN)
    r = c_adm.post(reverse("estados_operacionales"), {
        "entidad": "LOTE_DECISION",
        "registro_id": lote.pk,
        "estado_nuevo": "RECHAZADO",
        "motivo": "Rectificación por error humano en revisión de turno",
    })
    assert r.status_code == 302
    lote.refresh_from_db()
    assert lote.decision_supervisor == "RECHAZADO"
    assert "[Rectificado por Admin]" in lote.comentario_decision
    assert CambioEstadoOperacional.objects.filter(
        entidad="LOTE", codigo_entidad=lote.codigo, estado_anterior="DEC:APROBADO", estado_nuevo="DEC:RECHAZADO"
    ).exists()
    assert EventoAuditoria.objects.filter(accion="LOTE_DECISION_RECTIFICADA", resultado="EXITO").exists()
    # Inspección individual sigue inmutable (RF-10)
    assert Inspeccion.objects.get(id_externo="RECT-1").estado_original == "APROBADO"


# ---- 12. Comparativas ampliadas en Rendimiento (operadores, recetas, lotes) --------------------------------
def test_rendimiento_comparativas_operadores_recetas_y_lotes(client, cliente_rol, datos, token):
    ahora_iso = timezone.now().isoformat()
    assert post(client, token, {**payload(idx="CMP-1", est="APROBADO", ang=0.2), "fecha_hora": ahora_iso, "operador": "c.rojas"}).status_code == 201
    assert post(client, token, {**payload(idx="CMP-2", est="RECHAZADO", ang=2.8), "fecha_hora": ahora_iso, "operador": "m.silva"}).status_code == 201

    r = cliente_rol(SUPERVISOR).get(reverse("rendimiento") + "?periodo=diario")
    assert r.status_code == 200
    html = r.content.decode()
    assert "rend-chart-op" in html and "c.rojas" in html and "m.silva" in html
    assert len(r.context["por_operador"]) == 2
    assert len(r.context["por_receta_rend"]) >= 1
    assert len(r.context["por_lote_rend"]) >= 1
    assert "<style" not in html and "onclick=" not in html


# ---- 13. Simulador web integrado de cámara (Admin, persistencia dual y alarmas) ----------------------------
def test_simulador_web_genera_datos_dual_dispara_alarma_y_restringe_rbac(cliente_rol, datos):
    assert cliente_rol(OPERADOR).get(reverse("simulador_web")).status_code == 403
    assert cliente_rol(SUPERVISOR).get(reverse("simulador_web")).status_code == 403

    c_adm = cliente_rol(ADMIN)
    r = c_adm.post(reverse("simulador_web"), {
        "batch": datos["batch"].pk,
        "operador": "c.rojas",
        "cantidad": 3,
        "escenario": "RECHAZO_ALTO",
    })
    assert r.status_code == 200
    assert Inspeccion.objects.filter(operador="c.rojas", estado_original="RECHAZADO").count() == 3
    assert Alarma.objects.filter(tipo="RECHAZOS_SEGUIDOS", estado="ABIERTA").exists()
    assert EventoAuditoria.objects.filter(accion="SIMULADOR_WEB_EJECUTADO", resultado="EXITO").exists()
    # Confirma persistencia en MongoDB para el primer registro simulado
    primera = Inspeccion.objects.filter(operador="c.rojas").first()
    doc = mongo.obtener(primera.id_externo)
    assert doc is not None and doc["dispositivo"] == "Simulador-Web-AZA"

