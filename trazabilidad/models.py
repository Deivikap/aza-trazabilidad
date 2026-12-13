import hashlib
import secrets
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Receta(models.Model):
    codigo = models.CharField(max_length=40, unique=True)
    nombre = models.CharField(max_length=100)
    espesor_mm = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("5.50"))
    tipo_acero = models.CharField(max_length=40, default="SAE 1006")
    rendimiento_km = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("8.00"))
    angulo_ideal = models.DecimalField(max_digits=6, decimal_places=3, default=Decimal("0.000"))
    tol_angular_min = models.DecimalField(max_digits=6, decimal_places=3)
    tol_angular_max = models.DecimalField(max_digits=6, decimal_places=3)
    activa = models.BooleanField(default=True, db_index=True)

    def clean(self):
        if (
            self.tol_angular_min is not None
            and self.tol_angular_max is not None
            and self.tol_angular_min >= self.tol_angular_max
        ):
            raise ValidationError("La tolerancia mínima debe ser menor que la máxima.")
        if (
            self.angulo_ideal is not None
            and self.tol_angular_min is not None
            and self.tol_angular_max is not None
            and not (self.tol_angular_min <= self.angulo_ideal <= self.tol_angular_max)
        ):
            raise ValidationError("El ángulo ideal de salida debe ubicarse dentro del rango de tolerancia.")
        if self.espesor_mm is not None and self.espesor_mm <= 0:
            raise ValidationError("El espesor del alambrón debe ser mayor a 0 mm.")
        if self.rendimiento_km is not None and self.rendimiento_km <= 0:
            raise ValidationError("El rendimiento de la palanquilla debe ser mayor a 0 km.")

    def __str__(self):
        return f"{self.codigo} – {self.nombre}"


class Lote(models.Model):
    ESTADOS = [("ACTIVO", "Activo"), ("CERRADO", "Cerrado")]
    ESTADOS_REVISION = [("PENDIENTE", "Pendiente"), ("APROBADO", "Aprobado"), ("RECHAZADO", "Rechazado")]
    codigo = models.CharField(max_length=50, unique=True)
    fecha_registro = models.DateTimeField(auto_now_add=True, db_index=True)
    estado = models.CharField(max_length=10, choices=ESTADOS, default="ACTIVO")
    decision_supervisor = models.CharField(max_length=12, choices=ESTADOS_REVISION, default="PENDIENTE", db_index=True)
    supervisor_decision = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="lotes_revisados"
    )
    fecha_decision = models.DateTimeField(null=True, blank=True)
    comentario_decision = models.CharField(max_length=300, blank=True)

    def __str__(self):
        return self.codigo


class Batch(models.Model):
    ESTADOS = [("EN_PROCESO", "En proceso"), ("FIN", "Finalizado")]
    codigo = models.CharField(max_length=50, unique=True)
    lote = models.ForeignKey(Lote, on_delete=models.PROTECT, related_name="batches")
    receta = models.ForeignKey(Receta, on_delete=models.PROTECT, null=True, blank=True, related_name="batches")
    fecha_registro = models.DateTimeField(auto_now_add=True, db_index=True)
    estado = models.CharField(max_length=12, choices=ESTADOS, default="EN_PROCESO")

    def __str__(self):
        return self.codigo


class Inspeccion(models.Model):
    """Resultado emitido por la cámara. La clasificación original es inmutable (RF-10)."""
    ESTADOS = [("APROBADO", "Aprobado"), ("RECHAZADO", "Rechazado"), ("SIN_RECETA", "Sin receta")]
    PROTEGIDOS = ("id_externo", "batch_id", "fecha_hora", "medicion_angular", "estado_original", "limite_min", "limite_max")

    id_externo = models.CharField(max_length=64, unique=True)
    batch = models.ForeignKey(Batch, on_delete=models.PROTECT, related_name="inspecciones")
    fecha_hora = models.DateTimeField()
    medicion_angular = models.DecimalField(max_digits=6, decimal_places=3)
    estado_original = models.CharField(max_length=12, choices=ESTADOS)
    fecha_recepcion = models.DateTimeField(auto_now_add=True)
    limite_min = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)  # snapshot (RF-25)
    limite_max = models.DecimalField(max_digits=6, decimal_places=3, null=True, blank=True)
    operador = models.CharField(max_length=60, blank=True, default="", db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=["batch", "-fecha_hora"], name="idx_insp_batch_fecha"),      # trazabilidad por batch (CU05)
            models.Index(fields=["fecha_hora"], name="idx_insp_fecha"),                    # historial por rango de fechas (CU06)
            models.Index(fields=["estado_original", "fecha_hora"], name="idx_insp_estado_fecha"),  # filtro por estado + fechas
        ]
        ordering = ["-fecha_hora"]

    def save(self, *args, **kwargs):
        if self.pk:
            actual = Inspeccion.objects.get(pk=self.pk)
            for campo in self.PROTEGIDOS:
                if getattr(actual, campo) != getattr(self, campo):
                    raise ValidationError("La clasificación y el resultado original son inmutables.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Las inspecciones no se eliminan.")

    def __str__(self):
        return self.id_externo


class Observacion(models.Model):
    inspeccion = models.ForeignKey(Inspeccion, on_delete=models.PROTECT, related_name="observaciones")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    contenido = models.CharField(max_length=500)
    fecha_hora = models.DateTimeField(auto_now_add=True, db_index=True)


class EventoAuditoria(models.Model):
    """Bitácora append-only (RF-15, RF-23)."""
    RESULTADOS = [("EXITO", "Éxito"), ("FALLO", "Fallo")]
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    origen = models.CharField(max_length=60)
    accion = models.CharField(max_length=80, db_index=True)
    entidad_afectada = models.CharField(max_length=50, blank=True)
    id_registro_afectado = models.CharField(max_length=64, blank=True)
    resultado = models.CharField(max_length=5, choices=RESULTADOS)
    detalle_ip = models.CharField(max_length=45, blank=True)
    fecha_hora = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-fecha_hora", "-id"]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError("EventoAuditoria es de solo inserción.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("EventoAuditoria es de solo inserción.")


class Alarma(models.Model):
    TIPOS = [("SIN_RECETA", "Batch sin receta"), ("RECHAZOS_SEGUIDOS", "Rechazos consecutivos")]
    ESTADOS = [("ABIERTA", "Abierta"), ("RECONOCIDA", "Reconocida")]
    inspeccion = models.ForeignKey(Inspeccion, on_delete=models.PROTECT, related_name="alarmas")
    tipo = models.CharField(max_length=20, choices=TIPOS)
    estado = models.CharField(max_length=12, choices=ESTADOS, default="ABIERTA")
    fecha_hora = models.DateTimeField(auto_now_add=True)
    usuario_rec = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    fecha_rec = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-fecha_hora"]
        indexes = [models.Index(fields=["estado", "-fecha_hora"], name="idx_alarma_estado_fecha")]


class AlertaSeguridad(models.Model):
    """Notificaciones en tiempo real al Supervisor y Administrador ante bloqueos o intentos fallidos."""
    TIPOS = [
        ("BLOQUEO_CUENTA", "Cuenta bloqueada por intentos fallidos"),
        ("INTENTOS_FALLIDOS", "Intentos fallidos reiterados"),
    ]
    ESTADOS = [("ABIERTA", "Abierta"), ("RESUELTA", "Resuelta")]

    username = models.CharField(max_length=150, db_index=True)
    ip_origen = models.CharField(max_length=45, blank=True)
    tipo = models.CharField(max_length=25, choices=TIPOS)
    intentos = models.PositiveSmallIntegerField(default=1)
    estado = models.CharField(max_length=12, choices=ESTADOS, default="ABIERTA", db_index=True)
    fecha_hora = models.DateTimeField(auto_now_add=True, db_index=True)
    resuelta_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="alertas_seg_resueltas"
    )
    fecha_resolucion = models.DateTimeField(null=True, blank=True)
    motivo_resolucion = models.CharField(max_length=250, blank=True)

    class Meta:
        ordering = ["-fecha_hora", "-id"]


class CambioEstadoOperacional(models.Model):
    """Registro inmutable de cambios de estados operacionales autorizados por el Administrador."""
    ENTIDADES = [("LOTE", "Lote"), ("BATCH", "Batch"), ("ALARMA", "Alarma")]

    entidad = models.CharField(max_length=12, choices=ENTIDADES, db_index=True)
    codigo_entidad = models.CharField(max_length=64, db_index=True)
    estado_anterior = models.CharField(max_length=20)
    estado_nuevo = models.CharField(max_length=20)
    motivo = models.CharField(max_length=300)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="cambios_estado")
    fecha_hora = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-fecha_hora", "-id"]

    def save(self, *args, **kwargs):
        if self.pk:
            raise ValidationError("CambioEstadoOperacional es de solo inserción.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("CambioEstadoOperacional es de solo inserción.")


class ColaReconciliacionMongo(models.Model):
    """Patrón Outbox: resguarda el JSON original íntegro ante caídas de MongoDB para reconciliación automática."""
    id_externo = models.CharField(max_length=64, unique=True)
    payload_json = models.TextField()
    sincronizado = models.BooleanField(default=False, db_index=True)
    intentos = models.PositiveIntegerField(default=0)
    ultimo_error = models.CharField(max_length=250, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    sincronizado_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["creado_en"]


class ApiToken(models.Model):
    """Credencial M2M del sistema de inspección. Solo se guarda el hash SHA-256."""
    nombre = models.CharField(max_length=60)
    token_hash = models.CharField(max_length=64, unique=True)
    activo = models.BooleanField(default=True)
    creado = models.DateTimeField(auto_now_add=True)
    expira_en = models.DateTimeField(null=True, blank=True)
    ultimo_uso = models.DateTimeField(null=True, blank=True)

    @staticmethod
    def hash(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def esta_vigente(self) -> bool:
        if not self.activo:
            return False
        if self.expira_en and timezone.now() >= self.expira_en:
            return False
        return True

    @classmethod
    def crear(cls, nombre: str, expira_en=None):
        token = secrets.token_urlsafe(32)
        obj = cls.objects.create(nombre=nombre, token_hash=cls.hash(token), expira_en=expira_en)
        return obj, token


class ConfiguracionSeguridad(models.Model):
    """Parámetros de bloqueo por intentos fallidos (RNF-01) administrables por el rol Administrador."""
    max_intentos_login = models.PositiveSmallIntegerField(default=5)
    minutos_bloqueo = models.PositiveSmallIntegerField(default=15)
    actualizado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    def clean(self):
        if self.max_intentos_login is None or not (3 <= self.max_intentos_login <= 10):
            raise ValidationError("El límite de intentos fallidos debe estar entre 3 y 10.")
        if self.minutos_bloqueo is None or not (5 <= self.minutos_bloqueo <= 120):
            raise ValidationError("El tiempo de bloqueo debe estar entre 5 y 120 minutos.")

    @classmethod
    def actual(cls):
        obj, _ = cls.objects.get_or_create(pk=1, defaults={"max_intentos_login": 5, "minutos_bloqueo": 15})
        return obj
