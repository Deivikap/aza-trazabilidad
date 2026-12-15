from django.contrib.auth import views as auth
from django.urls import path

from . import views
from .api import IngestaView
from .views_password import ConfirmarReset, SolicitarReset

urlpatterns = [
    path("healthz/", views.healthz, name="healthz"),
    path("acerca-de/", views.acerca_de, name="acerca_de"),
    path("", views.dashboard, name="dashboard"),
    path("login/", views.LoginConCaptchaView.as_view(), name="login"),
    path("password/recuperar/", SolicitarReset.as_view(), name="password_reset"),
    path("password/recuperar/enviado/", auth.PasswordResetDoneView.as_view(template_name="trazabilidad/password_reset_done.html"), name="password_reset_done"),
    path("password/restablecer/<uidb64>/<token>/", ConfirmarReset.as_view(), name="password_reset_confirm"),
    path("password/restablecida/", auth.PasswordResetCompleteView.as_view(template_name="trazabilidad/password_reset_complete.html"), name="password_reset_complete"),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("historial/", views.historial, name="historial"),
    path("historial/exportar/", views.exportar_csv, name="exportar_csv"),
    path("informe-gestion/", views.informe_gestion, name="informe_gestion"),
    path("rendimiento/", views.rendimiento, name="rendimiento"),
    path("lotes/revision/", views.revision_lotes, name="revision_lotes"),
    path("lotes/<int:pk>/decidir/", views.lote_decidir, name="lote_decidir"),
    path("inspecciones/<int:pk>/", views.detalle, name="detalle"),
    path("trazabilidad/", views.trazabilidad, name="trazabilidad"),
    path("alarmas/", views.alarmas, name="alarmas"),
    path("alarmas/<int:pk>/reconocer/", views.reconocer, name="reconocer"),
    path("seguridad/alertas/", views.alertas_seguridad, name="alertas_seguridad"),
    path("seguridad/desbloquear/<str:username>/", views.desbloquear_usuario, name="desbloquear_usuario"),
    path("seguridad/habilitar/<int:pk>/", views.habilitar_operador, name="habilitar_operador"),
    path("administracion/estados/", views.estados_operacionales, name="estados_operacionales"),
    path("administracion/simulador/", views.simulador_web, name="simulador_web"),
    path("administracion/usuarios/", views.usuarios, name="usuarios"),
    path("administracion/seguridad/", views.config_seguridad, name="config_seguridad"),
    path("administracion/usuarios/<int:pk>/editar/", views.usuario_editar, name="usuario_editar"),
    path("administracion/usuarios/<int:pk>/toggle/", views.usuario_toggle, name="usuario_toggle"),
    path("administracion/usuarios/<int:pk>/reset/", views.usuario_reset, name="usuario_reset"),
    path("administracion/lotes/", views.lotes, name="lotes"),
    path("administracion/lotes/<int:pk>/editar/", views.lote_editar, name="lote_editar"),
    path("administracion/lotes/<int:pk>/eliminar/", views.lote_eliminar, name="lote_eliminar"),
    path("administracion/batches/<int:pk>/editar/", views.batch_editar, name="batch_editar"),
    path("administracion/batches/<int:pk>/eliminar/", views.batch_eliminar, name="batch_eliminar"),
    path("administracion/recetas/", views.recetas, name="recetas"),
    path("administracion/recetas/<int:pk>/", views.recetas, name="receta_editar"),
    path("administracion/recetas/<int:pk>/eliminar/", views.receta_eliminar, name="receta_eliminar"),
    path("administracion/auditoria/", views.auditoria, name="auditoria"),
    path("api/v1/inspecciones/", IngestaView.as_view(), name="api_ingesta"),
]
