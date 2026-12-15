import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q, Sum

from datetime import timedelta

from django.utils import timezone

MENSAJE_INMUTABLE = "Los movimientos del libro mayor no se modifican ni se eliminan."


class MovimientoQuerySet(models.QuerySet):
    """Cierra las dos puertas que se saltan el metodo save del modelo."""

    def update(self, **kwargs):
        raise ValidationError(MENSAJE_INMUTABLE, code="movimiento_inmutable")

    def delete(self):
        raise ValidationError(MENSAJE_INMUTABLE, code="movimiento_inmutable")


class Movimiento(models.Model):
    """Asiento del libro mayor. Solo se inserta.

    El monto lleva signo: positivo cuando entra dinero a la cuenta y negativo
    cuando sale. El saldo nunca se almacena, se obtiene sumando los asientos.
    Una transferencia son dos asientos con la misma referencia, uno negativo
    en el origen y uno positivo en el destino, cuya suma es exactamente cero.
    """

    class Tipo(models.TextChoices):
        CARGA = "CARGA", "Carga de saldo"
        ENVIO = "ENVIO", "Envio a otra cuenta"
        RECEPCION = "RECEPCION", "Recepcion desde otra cuenta"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cuenta = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="movimientos",
    )
    tipo = models.CharField(max_length=12, choices=Tipo.choices)
    monto = models.DecimalField(max_digits=12, decimal_places=2)
    referencia = models.UUIDField(
        help_text="Agrupa los asientos de una misma operacion."
    )
    contraparte = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="movimientos_como_contraparte",
    )
    creado_en = models.DateTimeField(auto_now_add=True)

    objects = MovimientoQuerySet.as_manager()

    class Meta:
        ordering = ["-creado_en"]
        constraints = [
            # Una operacion deja como mucho un asiento por cuenta: reintentar
            # la misma transferencia no puede descontar dos veces.
            models.UniqueConstraint(
                fields=["cuenta", "referencia"],
                name="movimiento_unico_por_cuenta_y_referencia",
            ),
            models.CheckConstraint(
                condition=~Q(monto=0),
                name="movimiento_monto_distinto_de_cero",
            ),
            # El signo tiene que concordar con el tipo o la base lo rechaza,
            # aunque el error venga de un bug de la aplicacion.
            models.CheckConstraint(
                condition=(
                    Q(tipo="ENVIO", monto__lt=0)
                    | Q(tipo__in=["CARGA", "RECEPCION"], monto__gt=0)
                ),
                name="movimiento_signo_coherente",
            ),
        ]
        indexes = [models.Index(fields=["cuenta", "-creado_en"])]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError(MENSAJE_INMUTABLE, code="movimiento_inmutable")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError(MENSAJE_INMUTABLE, code="movimiento_inmutable")

    def __str__(self):
        return f"{self.tipo} {self.monto}"


def saldo_de(usuario) -> Decimal:
    """Suma de los asientos de la cuenta. No lee ningun campo de saldo."""
    total = Movimiento.objects.filter(cuenta=usuario).aggregate(total=Sum("monto"))[
        "total"
    ]
    return total if total is not None else Decimal("0.00")

# Un QR de cobro vive poco a proposito: cuanto menos tiempo este vigente,
# menos sirve una foto del codigo tomada por encima del hombro.
DURACION_COBRO = timedelta(minutes=5)


def expiracion_por_defecto():
    return timezone.now() + DURACION_COBRO


class Cobro(models.Model):
    """Cobro con codigo QR dinamico: un solo uso y vigencia breve."""

    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente de pago"
        PAGADO = "PAGADO", "Pagado"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    comercio = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="cobros",
    )
    monto = models.DecimalField(max_digits=12, decimal_places=2)
    # El token es lo unico que viaja dentro del QR. Es un UUID4, con ciento
    # veintidos bits de azar y sin relacion con el cobro anterior: no se puede
    # adivinar ni recorrer para pagar o leer cobros ajenos.
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    estado = models.CharField(
        max_length=10, choices=Estado.choices, default=Estado.PENDIENTE
    )
    expira_en = models.DateTimeField(default=expiracion_por_defecto)
    creado_en = models.DateTimeField(auto_now_add=True)
    pagado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="cobros_pagados",
    )
    # Referencia de la transferencia que lo pago: enlaza el cobro con los dos
    # asientos del libro mayor, de modo que el comprobante es verificable.
    referencia_pago = models.UUIDField(null=True, blank=True)

    class Meta:
        ordering = ["-creado_en"]
        constraints = [
            models.CheckConstraint(
                condition=Q(monto__gt=0), name="cobro_monto_positivo"
            ),
        ]

    @property
    def vigente(self):
        return (
            self.estado == self.Estado.PENDIENTE and self.expira_en > timezone.now()
        )

    def __str__(self):
        return f"Cobro {self.monto} {self.estado}"