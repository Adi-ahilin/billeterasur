from decimal import Decimal

from rest_framework import serializers

from apps.accounts.serializers import SerializerEstricto
from apps.accounts.validators import normalize_rut, validate_rut

MONTO_MINIMO = Decimal("1.00")
MONTO_MAXIMO = Decimal("500000.00")


class TransferenciaSerializer(SerializerEstricto):
    """Rechaza cualquier campo que no este declarado aqui."""

    rut_destino = serializers.CharField(max_length=13)
    monto = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=MONTO_MINIMO,
        max_value=MONTO_MAXIMO,
    )
    operacion = serializers.UUIDField(
        help_text="Identificador que el cliente genera una vez por intento."
    )

    def validate_rut_destino(self, valor):
        rut = normalize_rut(valor)
        validate_rut(rut)
        return rut


class ConsultaDestinatarioSerializer(SerializerEstricto):
    rut = serializers.CharField(max_length=13)

    def validate_rut(self, valor):
        rut = normalize_rut(valor)
        validate_rut(rut)
        return rut


class CobroSerializer(SerializerEstricto):
    monto = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=MONTO_MINIMO,
        max_value=MONTO_MAXIMO,
    )


class PagoCobroSerializer(SerializerEstricto):
    # Solo el token. No hay campo monto a proposito, y como el serializador
    # rechaza lo no declarado, mandarlo devuelve 400 en vez de ignorarse.
    token = serializers.UUIDField()    