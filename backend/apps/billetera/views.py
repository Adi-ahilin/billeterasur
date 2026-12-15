from django.contrib.auth import get_user_model
import logging

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.enmascarado import enmascarar_nombre, enmascarar_rut

from .models import Movimiento, saldo_de
from .serializers import ConsultaDestinatarioSerializer, TransferenciaSerializer
from .servicios import MENSAJE_DESTINO, MENSAJE_PROPIA, ErrorTransferencia, transferir

from .models import Cobro, Movimiento, saldo_de
from .serializers import (
    CobroSerializer,
    ConsultaDestinatarioSerializer,
    PagoCobroSerializer,
    TransferenciaSerializer,
)
from .servicios import (
    MENSAJE_COBRO,
    MENSAJE_DESTINO,
    MENSAJE_PROPIA,
    ErrorCobro,
    ErrorTransferencia,
    pagar_cobro,
    qr_en_base64,
    transferir,
)

logger = logging.getLogger("seguridad")

MOVIMIENTOS_VISIBLES = 10


class SaldoView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        movimientos = Movimiento.objects.filter(cuenta=request.user).select_related(
            "contraparte"
        )[:MOVIMIENTOS_VISIBLES]
        return Response(
            {
                "saldo": str(saldo_de(request.user)),
                "movimientos": [
                    {
                        "tipo": m.tipo,
                        "monto": str(m.monto),
                        "fecha": m.creado_en.isoformat(),
                        # La contraparte tambien va enmascarada: la pantalla de
                        # saldo se mira en lugares publicos.
                        "contraparte": (
                            enmascarar_rut(m.contraparte.rut)
                            if m.contraparte_id
                            else None
                        ),
                    }
                    for m in movimientos
                ],
            }
        )


class TransferenciaView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "transferencia"

    def post(self, request):
        serializer = TransferenciaSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        datos = serializer.validated_data

        try:
            envio, repetida = transferir(
                request.user,
                datos["rut_destino"],
                datos["monto"],
                datos["operacion"],
            )
        except ErrorTransferencia as error:
            # Se registra el motivo y quien intento, nunca el monto ni el RUT
            # de destino: el registro no debe contener datos personales.
            logger.warning(
                "transferencia rechazada usuario=%s motivo=%s",
                request.user.pk,
                error.codigo,
            )
            return Response({"detail": error.mensaje}, status=400)

        logger.info(
            "transferencia %s usuario=%s operacion=%s",
            "repetida" if repetida else "realizada",
            request.user.pk,
            datos["operacion"],
        )
        return Response(
            {
                "operacion": str(envio.referencia),
                "monto": str(-envio.monto),
                "destinatario": enmascarar_nombre(envio.contraparte.full_name),
                "saldo": str(saldo_de(request.user)),
                "repetida": repetida,
            },
            status=200 if repetida else 201,
        )


class DestinatarioView(APIView):
    """Confirma a quien se va a enviar, sin permitir construir un listado.

    La enumeracion no se vuelve imposible, se vuelve cara y atribuible: exige
    una cuenta verificada, queda registrada con el identificador de quien
    consulta, esta limitada a veinte consultas por hora y entrega el nombre
    recortado. Decirlo asi es mas honesto que afirmar que no se puede.
    """

    permission_classes = [IsAuthenticated]
    throttle_scope = "destinatario"

    def get(self, request):
        serializer = ConsultaDestinatarioSerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        rut = serializer.validated_data["rut"]

        logger.info("consulta de destinatario usuario=%s", request.user.pk)

        if rut == request.user.rut:
            return Response({"detail": MENSAJE_PROPIA}, status=400)

        Usuario = get_user_model()
        destino = Usuario.objects.filter(rut=rut, is_active=True).first()
        if destino is None:
            # Misma respuesta para cuenta inexistente, sin verificar o inactiva.
            return Response({"detail": MENSAJE_DESTINO}, status=404)

        return Response(
            {
                "rut": enmascarar_rut(destino.rut),
                "nombre": enmascarar_nombre(destino.full_name),
            }
        )


class CobroView(APIView):
    """El comercio genera el cobro y recibe el QR para mostrarlo en pantalla."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "cobro"

    def post(self, request):
        serializer = CobroSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cobro = Cobro.objects.create(
            comercio=request.user, monto=serializer.validated_data["monto"]
        )
        logger.info("cobro creado usuario=%s cobro=%s", request.user.pk, cobro.id)
        return Response(
            {
                "token": str(cobro.token),
                "monto": str(cobro.monto),
                "expira_en": cobro.expira_en.isoformat(),
                "qr": qr_en_base64(str(cobro.token)),
            },
            status=201,
        )


class DetalleCobroView(APIView):
    """Quien va a pagar consulta que le estan cobrando antes de confirmar."""

    permission_classes = [IsAuthenticated]
    throttle_scope = "cobro"

    def get(self, request, token):
        cobro = Cobro.objects.filter(token=token).select_related("comercio").first()
        if cobro is None or not cobro.vigente:
            return Response({"detail": MENSAJE_COBRO}, status=404)
        return Response(
            {
                "monto": str(cobro.monto),
                "comercio": enmascarar_nombre(cobro.comercio.full_name),
                "expira_en": cobro.expira_en.isoformat(),
            }
        )


class PagoCobroView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_scope = "transferencia"

    def post(self, request):
        serializer = PagoCobroSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            cobro, envio = pagar_cobro(request.user, serializer.validated_data["token"])
        except (ErrorCobro, ErrorTransferencia) as error:
            logger.warning(
                "pago de cobro rechazado usuario=%s motivo=%s",
                request.user.pk,
                error.codigo,
            )
            return Response({"detail": error.mensaje}, status=400)

        logger.info("cobro pagado usuario=%s cobro=%s", request.user.pk, cobro.id)
        return Response(
            {
                "monto": str(cobro.monto),
                "comercio": enmascarar_nombre(cobro.comercio.full_name),
                "operacion": str(envio.referencia),
                "saldo": str(saldo_de(request.user)),
            },
            status=201,
        )    