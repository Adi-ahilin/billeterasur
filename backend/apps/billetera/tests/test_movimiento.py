import uuid
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.billetera.models import Movimiento, saldo_de

from .fabrica import cargar, crear_usuario


class SaldoTests(TestCase):
    def setUp(self):
        self.ana = crear_usuario("12345678-5")

    def test_cuenta_sin_movimientos_tiene_saldo_cero(self):
        self.assertEqual(saldo_de(self.ana), Decimal("0.00"))

    def test_el_saldo_es_la_suma_de_los_asientos(self):
        cargar(self.ana, "10000")
        cargar(self.ana, "5500.50")
        self.assertEqual(saldo_de(self.ana), Decimal("15500.50"))


class InmutabilidadTests(TestCase):
    def setUp(self):
        self.ana = crear_usuario("12345678-5")
        self.movimiento = cargar(self.ana, "10000")

    def test_no_se_puede_modificar_un_movimiento_guardado(self):
        self.movimiento.monto = Decimal("99999")
        with self.assertRaises(ValidationError):
            self.movimiento.save()

    def test_no_se_puede_modificar_con_actualizacion_masiva(self):
        with self.assertRaises(ValidationError):
            Movimiento.objects.filter(pk=self.movimiento.pk).update(
                monto=Decimal("99999")
            )

    def test_no_se_puede_eliminar_un_movimiento(self):
        with self.assertRaises(ValidationError):
            self.movimiento.delete()

    def test_no_se_puede_eliminar_con_borrado_masivo(self):
        with self.assertRaises(ValidationError):
            Movimiento.objects.filter(pk=self.movimiento.pk).delete()

    def test_el_saldo_no_cambia_despues_de_los_intentos(self):
        self.assertEqual(saldo_de(self.ana), Decimal("10000.00"))


class RestriccionesDeBaseTests(TestCase):
    """Lo que la base rechaza aunque la aplicacion tenga un error."""

    def setUp(self):
        self.ana = crear_usuario("12345678-5")

    def test_rechaza_un_envio_con_monto_positivo(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Movimiento.objects.create(
                cuenta=self.ana,
                tipo=Movimiento.Tipo.ENVIO,
                monto=Decimal("1000"),
                referencia=uuid.uuid4(),
            )

    def test_rechaza_monto_cero(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Movimiento.objects.create(
                cuenta=self.ana,
                tipo=Movimiento.Tipo.CARGA,
                monto=Decimal("0"),
                referencia=uuid.uuid4(),
            )

    def test_rechaza_dos_asientos_de_la_misma_operacion_en_una_cuenta(self):
        referencia = uuid.uuid4()
        Movimiento.objects.create(
            cuenta=self.ana,
            tipo=Movimiento.Tipo.CARGA,
            monto=Decimal("1000"),
            referencia=referencia,
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Movimiento.objects.create(
                cuenta=self.ana,
                tipo=Movimiento.Tipo.CARGA,
                monto=Decimal("500"),
                referencia=referencia,
            )