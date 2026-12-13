"""Migración v4.0.0: campos ampliados de Receta, operador en Inspeccion, AlertaSeguridad,
CambioEstadoOperacional, ColaReconciliacionMongo (Outbox) y vigencia de ApiToken.
Reaplica triggers de inmutabilidad en SQLite tras alterar Inspeccion.
"""
import importlib
from decimal import Decimal

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def _reaplicar_triggers_sqlite(apps, schema_editor):
    """En SQLite, ALTER TABLE reconstruye la tabla y descarta los triggers previos."""
    if schema_editor.connection.vendor != "sqlite":
        return
    m = importlib.import_module("trazabilidad.migrations.0002_triggers_inmutabilidad")
    for t in ("trg_insp_no_update", "trg_insp_no_delete"):
        schema_editor.execute(f"DROP TRIGGER IF EXISTS {t}")
    for sql in m._sqlite()[:2]:
        schema_editor.execute(sql)


def _noop(apps, schema_editor):
    return None


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("trazabilidad", "0004_seguridad_y_decision_lote"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="receta",
            name="espesor_mm",
            field=models.DecimalField(decimal_places=2, default=Decimal("5.50"), max_digits=5),
        ),
        migrations.AddField(
            model_name="receta",
            name="tipo_acero",
            field=models.CharField(default="SAE 1006", max_length=40),
        ),
        migrations.AddField(
            model_name="receta",
            name="rendimiento_km",
            field=models.DecimalField(decimal_places=2, default=Decimal("8.00"), max_digits=5),
        ),
        migrations.AddField(
            model_name="receta",
            name="angulo_ideal",
            field=models.DecimalField(decimal_places=3, default=Decimal("0.000"), max_digits=6),
        ),
        migrations.AddField(
            model_name="inspeccion",
            name="operador",
            field=models.CharField(blank=True, db_index=True, default="", max_length=60),
        ),
        migrations.AddField(
            model_name="apitoken",
            name="expira_en",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="apitoken",
            name="ultimo_uso",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name="AlertaSeguridad",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("username", models.CharField(db_index=True, max_length=150)),
                ("ip_origen", models.CharField(blank=True, max_length=45)),
                ("tipo", models.CharField(choices=[("BLOQUEO_CUENTA", "Cuenta bloqueada por intentos fallidos"), ("INTENTOS_FALLIDOS", "Intentos fallidos reiterados")], max_length=25)),
                ("intentos", models.PositiveSmallIntegerField(default=1)),
                ("estado", models.CharField(choices=[("ABIERTA", "Abierta"), ("RESUELTA", "Resuelta")], db_index=True, default="ABIERTA", max_length=12)),
                ("fecha_hora", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("fecha_resolucion", models.DateTimeField(blank=True, null=True)),
                ("motivo_resolucion", models.CharField(blank=True, max_length=250)),
                ("resuelta_por", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="alertas_seg_resueltas", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-fecha_hora", "-id"]},
        ),
        migrations.CreateModel(
            name="CambioEstadoOperacional",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("entidad", models.CharField(choices=[("LOTE", "Lote"), ("BATCH", "Batch"), ("ALARMA", "Alarma")], db_index=True, max_length=12)),
                ("codigo_entidad", models.CharField(db_index=True, max_length=64)),
                ("estado_anterior", models.CharField(max_length=20)),
                ("estado_nuevo", models.CharField(max_length=20)),
                ("motivo", models.CharField(max_length=300)),
                ("fecha_hora", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("usuario", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="cambios_estado", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-fecha_hora", "-id"]},
        ),
        migrations.CreateModel(
            name="ColaReconciliacionMongo",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("id_externo", models.CharField(max_length=64, unique=True)),
                ("payload_json", models.TextField()),
                ("sincronizado", models.BooleanField(db_index=True, default=False)),
                ("intentos", models.PositiveIntegerField(default=0)),
                ("ultimo_error", models.CharField(blank=True, max_length=250)),
                ("creado_en", models.DateTimeField(auto_now_add=True)),
                ("sincronizado_en", models.DateTimeField(blank=True, null=True)),
            ],
            options={"ordering": ["creado_en"]},
        ),
        migrations.RunPython(_reaplicar_triggers_sqlite, _noop),
    ]
