from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum

from .models import Movimiento

# Un unico mensaje para destino inexistente, sin verificar o inactivo: si
# cada caso respondiera distinto, la API serviria para averiguar quien tiene
# cuenta en BilleteraSur recorriendo RUTs.
MENSAJE_DESTINO = "No es posible transferir a esa cuenta."
MENSAJE_SALDO = "Saldo insuficiente para realizar la transferencia."
MENSAJE_PROPIA = "No es posible transferir a la propia cuenta."


class ErrorTransferencia(Exception):
    def __init__(self, codigo, mensaje):
        self.codigo = codigo
        self.mensaje = mensaje
        super().__init__(mensaje)


def _saldo(cuenta_id):
    total = Movimiento.objects.filter(cuenta_id=cuenta_id).aggregate(
        total=Sum("monto")
    )["total"]
    return total if total is not None else Decimal("0.00")


@transaction.atomic
def transferir(origen, rut_destino, monto, operacion):
    """Mueve monto desde origen hacia la cuenta del rut indicado.

    Devuelve (movimiento_de_envio, ya_existia). Todo ocurre dentro de una
    transaccion: o quedan los dos asientos, o no queda ninguno.
    """
    Usuario = get_user_model()

    if origen.rut == rut_destino:
        raise ErrorTransferencia("cuenta_propia", MENSAJE_PROPIA)

    try:
        destino = Usuario.objects.get(rut=rut_destino, is_active=True)
    except Usuario.DoesNotExist:
        raise ErrorTransferencia("destino_no_disponible", MENSAJE_DESTINO)

    # Las dos cuentas se bloquean SIEMPRE ordenadas por identificador. Si cada
    # peticion bloqueara en el orden en que le conviene, dos transferencias
    # cruzadas entre las mismas dos cuentas se esperarian mutuamente para
    # siempre. El orden comun es lo que evita el interbloqueo.
    list(
        Usuario.objects.select_for_update()
        .filter(pk__in=[origen.pk, destino.pk])
        .order_by("pk")
    )

    # Con las cuentas bloqueadas, esta consulta ya no tiene carrera posible:
    # dos envios de la misma operacion no pueden pasar los dos por aqui.
    repetida = Movimiento.objects.filter(cuenta=origen, referencia=operacion).first()
    if repetida is not None:
        return repetida, True

    # El saldo se recalcula DENTRO del bloqueo. Leerlo antes seria leer un
    # numero que otra transferencia simultanea puede estar cambiando.
    if _saldo(origen.pk) < monto:
        raise ErrorTransferencia("saldo_insuficiente", MENSAJE_SALDO)

    envio = Movimiento.objects.create(
        cuenta=origen,
        tipo=Movimiento.Tipo.ENVIO,
        monto=-monto,
        referencia=operacion,
        contraparte=destino,
    )
    Movimiento.objects.create(
        cuenta=destino,
        tipo=Movimiento.Tipo.RECEPCION,
        monto=monto,
        referencia=operacion,
        contraparte=origen,
    )
    return envio, False