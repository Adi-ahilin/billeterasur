import uuid
from base64 import b64encode
from decimal import Decimal
from io import BytesIO

import segno
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import Cobro, Movimiento
# Un unico mensaje para destino inexistente, sin verificar o inactivo: si
# cada caso respondiera distinto, la API serviria para averiguar quien tiene
# cuenta en BilleteraSur recorriendo RUTs.
MENSAJE_DESTINO = "No es posible transferir a esa cuenta."
MENSAJE_SALDO = "Saldo insuficiente para realizar la transferencia."
MENSAJE_PROPIA = "No es posible transferir a la propia cuenta."
MENSAJE_COBRO = "El cobro no está disponible."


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

class ErrorCobro(Exception):
    def __init__(self, codigo, mensaje):
        self.codigo = codigo
        self.mensaje = mensaje
        super().__init__(mensaje)


def qr_en_base64(texto):
    """Devuelve el QR como imagen PNG en base64, lista para un atributo src.

    Se entrega como imagen y no como SVG a proposito: pintar en el navegador
    un SVG que viene del servidor exigiria dangerouslySetInnerHTML, que es
    justo lo que prohibe el control de la aplicacion.
    """
    memoria = BytesIO()
    segno.make(texto, error="m").save(memoria, kind="png", scale=6, border=2)
    return "data:image/png;base64," + b64encode(memoria.getvalue()).decode("ascii")


@transaction.atomic
def pagar_cobro(pagador, token):
    """Paga un cobro reutilizando el servicio de transferencia.

    El monto sale del cobro guardado, nunca de la peticion: el pagador solo
    envia el token. Si el monto viniera en el cuerpo, bastaria con cambiarlo
    en el navegador para pagar mil pesos una cuenta de cincuenta mil.
    """
    try:
        cobro = Cobro.objects.select_for_update().get(token=token)
    except Cobro.DoesNotExist:
        raise ErrorCobro("cobro_no_disponible", MENSAJE_COBRO)

    if cobro.comercio_id == pagador.pk:
        raise ErrorCobro("cobro_propio", "No es posible pagar un cobro propio.")
    # Las dos comprobaciones van DENTRO del bloqueo: si se hicieran antes,
    # dos personas podrian pasarlas a la vez con el mismo codigo.
    if cobro.estado != Cobro.Estado.PENDIENTE:
        raise ErrorCobro("cobro_usado", "Este cobro ya fue pagado.")
    if cobro.expira_en <= timezone.now():
        raise ErrorCobro("cobro_expirado", "El cobro expiró. Pide uno nuevo al comercio.")

    envio, _ = transferir(pagador, cobro.comercio.rut, cobro.monto, uuid.uuid4())

    cobro.estado = Cobro.Estado.PAGADO
    cobro.pagado_por = pagador
    cobro.referencia_pago = envio.referencia
    cobro.save(update_fields=["estado", "pagado_por", "referencia_pago"])
    return cobro, envio