from decimal import Decimal

from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.models import Group

from .models import Batch, ConfiguracionSeguridad, Lote, Receta
from .roles import ROLES

User = get_user_model()


class ObservacionForm(forms.Form):
    contenido = forms.CharField(
        max_length=500,
        widget=forms.Textarea(attrs={"rows": 3, "class": "form-control"}),
        label="Observación operativa",
    )

    def clean_contenido(self):
        v = self.cleaned_data["contenido"].strip()
        if not v:
            raise forms.ValidationError("La observación no puede estar vacía.")
        return v  # el escape anti-XSS lo aplica la plantilla al mostrarla


class UsuarioForm(forms.Form):
    username = forms.CharField(max_length=50, label="Usuario")
    first_name = forms.CharField(max_length=100, label="Nombre")
    email = forms.EmailField(label="Correo")
    rol = forms.ChoiceField(choices=[(r, r) for r in ROLES])
    password = forms.CharField(widget=forms.PasswordInput, label="Contraseña (mín. 12 caracteres)")

    def clean_username(self):
        u = self.cleaned_data["username"].strip()
        if User.objects.filter(username=u).exists():
            raise forms.ValidationError("Ya existe ese usuario.")
        return u

    def clean_email(self):
        e = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=e).exists():
            raise forms.ValidationError("Ya existe una cuenta registrada con ese correo.")
        return e

    def clean_password(self):
        p = self.cleaned_data["password"]
        password_validation.validate_password(p)
        return p

    def guardar(self):
        d = self.cleaned_data
        u = User.objects.create_user(d["username"], d["email"], d["password"], first_name=d["first_name"])
        u.groups.add(Group.objects.get(name=d["rol"]))
        return u


class UsuarioEditarForm(forms.Form):
    first_name = forms.CharField(max_length=100, label="Nombre")
    email = forms.EmailField(label="Correo")
    rol = forms.ChoiceField(choices=[(r, r) for r in ROLES])

    def __init__(self, *args, instance=None, **kwargs):
        self.instance = instance
        super().__init__(*args, **kwargs)

    def clean_email(self):
        e = self.cleaned_data["email"].strip().lower()
        qs = User.objects.filter(email__iexact=e)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Ya existe otra cuenta con ese correo.")
        return e

    def guardar(self):
        d = self.cleaned_data
        u = self.instance
        u.first_name = d["first_name"]
        u.email = d["email"]
        u.save(update_fields=["first_name", "email"])
        u.groups.clear()
        u.groups.add(Group.objects.get(name=d["rol"]))
        return u


class RecetaForm(forms.ModelForm):
    espesor_mm = forms.DecimalField(
        max_digits=5, decimal_places=2, required=False, initial=Decimal("5.50"), label="Espesor alambrón (mm)"
    )
    tipo_acero = forms.CharField(
        max_length=40, required=False, initial="SAE 1006", label="Tipo de acero"
    )
    rendimiento_km = forms.DecimalField(
        max_digits=5, decimal_places=2, required=False, initial=Decimal("8.00"), label="Rendimiento palanquilla (km/batch)"
    )
    angulo_ideal = forms.DecimalField(
        max_digits=6, decimal_places=3, required=False, initial=Decimal("0.000"), label="Ángulo ideal de salida (°)"
    )

    class Meta:
        model = Receta
        fields = [
            "codigo", "nombre", "espesor_mm", "tipo_acero", "rendimiento_km",
            "angulo_ideal", "tol_angular_min", "tol_angular_max", "activa",
        ]
        labels = {
            "codigo": "Código receta",
            "nombre": "Descripción",
            "tol_angular_min": "Tolerancia angular mín. (°)",
            "tol_angular_max": "Tolerancia angular máx. (°)",
            "activa": "Activa",
        }

    def clean_espesor_mm(self):
        v = self.cleaned_data.get("espesor_mm")
        return Decimal("5.50") if v is None else v

    def clean_tipo_acero(self):
        v = (self.cleaned_data.get("tipo_acero") or "").strip()
        return v or "SAE 1006"

    def clean_rendimiento_km(self):
        v = self.cleaned_data.get("rendimiento_km")
        return Decimal("8.00") if v is None else v

    def clean_angulo_ideal(self):
        v = self.cleaned_data.get("angulo_ideal")
        if v is not None:
            return v
        lo = self.cleaned_data.get("tol_angular_min")
        hi = self.cleaned_data.get("tol_angular_max")
        if lo is not None and hi is not None:
            return ((lo + hi) / Decimal("2")).quantize(Decimal("0.001"))
        return Decimal("0.000")


class LoteForm(forms.ModelForm):
    motivo_cambio = forms.CharField(
        max_length=300,
        required=False,
        label="Motivo del cambio de estado (auditoría)",
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Ej: Cierre de turno tras revisión"}),
    )

    class Meta:
        model = Lote
        fields = ["codigo", "estado"]


class BatchForm(forms.ModelForm):
    motivo_cambio = forms.CharField(
        max_length=300,
        required=False,
        label="Motivo del cambio de estado (auditoría)",
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Ej: Término de palanquilla de 8 km"}),
    )

    class Meta:
        model = Batch
        fields = ["codigo", "lote", "receta", "estado"]


class ConfiguracionSeguridadForm(forms.ModelForm):
    class Meta:
        model = ConfiguracionSeguridad
        fields = ["max_intentos_login", "minutos_bloqueo"]
        labels = {
            "max_intentos_login": "Máx. intentos fallidos antes de bloquear (3–10)",
            "minutos_bloqueo": "Duración del bloqueo en minutos (5–120)",
        }
        widgets = {
            "max_intentos_login": forms.NumberInput(attrs={"class": "form-control", "min": 3, "max": 10}),
            "minutos_bloqueo": forms.NumberInput(attrs={"class": "form-control", "min": 5, "max": 120}),
        }


class DecisionLoteForm(forms.Form):
    decision = forms.ChoiceField(choices=[("APROBADO", "Aprobar lote"), ("RECHAZADO", "Rechazar lote")])
    comentario = forms.CharField(max_length=300, required=False)

    def clean_comentario(self):
        return self.cleaned_data.get("comentario", "").strip()


class CambioEstadoOperacionalForm(forms.Form):
    entidad = forms.ChoiceField(choices=[
        ("LOTE", "Lote"),
        ("LOTE_DECISION", "Decisión de Lote"),
        ("BATCH", "Batch"),
        ("ALARMA", "Alarma"),
    ])
    registro_id = forms.IntegerField(min_value=1)
    estado_nuevo = forms.CharField(max_length=20)
    motivo = forms.CharField(max_length=300)

    def clean_motivo(self):
        m = self.cleaned_data.get("motivo", "").strip()
        if len(m) < 5:
            raise forms.ValidationError("Debes indicar un motivo descriptivo (mínimo 5 caracteres) para auditar el cambio.")
        return m


class SimuladorWebForm(forms.Form):
    ESCENARIOS = [
        ("NORMAL", "Operación normal (~80 % aprobadas, ~20 % rechazadas)"),
        ("APROBADO", "Dentro de tolerancia (todas aprobadas cerca del ángulo ideal)"),
        ("RECHAZO_ALTO", "Desviación sobre tolerancia (+° · guía Retrasar velocidad / alarma si >= 3)"),
        ("RECHAZO_BAJO", "Desviación bajo tolerancia (−° · guía Adelantar velocidad / alarma si >= 3)"),
        ("VARIOS_OPERADORES", "Comparativa multi-operador (distribuye entre 3 operadores de turno)"),
    ]
    batch = forms.ModelChoiceField(
        queryset=Batch.objects.select_related("lote", "receta").order_by("-fecha_registro"),
        label="Batch de destino (Lote / Receta)",
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )
    operador = forms.CharField(
        max_length=60,
        initial="operador_demo",
        label="Operador en turno",
        widget=forms.TextInput(attrs={"class": "form-control form-control-sm", "placeholder": "Ej: operador_demo, c.rojas, m.silva"}),
    )
    cantidad = forms.IntegerField(
        min_value=1,
        max_value=10,
        initial=3,
        label="Cantidad de inspecciones a simular (1–10)",
        widget=forms.NumberInput(attrs={"class": "form-control form-control-sm", "min": 1, "max": 10}),
    )
    escenario = forms.ChoiceField(
        choices=ESCENARIOS,
        initial="NORMAL",
        label="Escenario de simulación",
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )

    def clean_operador(self):
        return (self.cleaned_data.get("operador") or "").strip() or "operador_demo"
