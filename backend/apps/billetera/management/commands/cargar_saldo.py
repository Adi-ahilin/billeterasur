import uuid
from decimal import Decimal, InvalidOperation

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.validators import normalize_rut, validate_rut
from apps.billetera.models import Movimiento, saldo_de


class Command(BaseCommand):
    """Simula la carga de saldo mientras no existe la pasarela de pagos.

    Es deliberadamente un comando de administracion y no un endpoint: la carga
    de dinero no debe quedar expuesta en la API antes de que exista la
    integracion real con la pasarela, prevista para el Sprint 3.
    """

    help = "Registra una carga de saldo en la cuenta indicada por su RUT."

    def add_arguments(self, parser):
        parser.add_argument("rut", help="RUT de la cuenta, con o sin puntos.")
        parser.add_argument("monto", help="Monto a cargar, mayor que cero.")

    def handle(self, *args, **opciones):
        try:
            rut = normalize_rut(opciones["rut"])
            validate_rut(rut)
        except ValidationError as error:
            raise CommandError(f"RUT invalido: {error.messages[0]}")

        try:
            monto = Decimal(opciones["monto"]).quantize(Decimal("0.01"))
        except (InvalidOperation, TypeError):
            raise CommandError("El monto no es un numero valido.")
        if monto <= 0:
            raise CommandError("El monto tiene que ser mayor que cero.")

        Usuario = get_user_model()
        try:
            usuario = Usuario.objects.get(rut=rut)
        except Usuario.DoesNotExist:
            raise CommandError(f"No existe una cuenta con el RUT {rut}.")

        Movimiento.objects.create(
            cuenta=usuario,
            tipo=Movimiento.Tipo.CARGA,
            monto=monto,
            referencia=uuid.uuid4(),
        )
        self.stdout.write(
            self.style.SUCCESS(f"Carga registrada. Saldo de {rut}: {saldo_de(usuario)}")
        )