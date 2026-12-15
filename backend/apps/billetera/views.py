from django.contrib.auth import get_user_model
import logging

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.enmascarado import enmascarar_nombre, enmascarar_rut

from .models import Movimiento, saldo_de
from .serializers import ConsultaDestinatarioSerializer, TransferenciaSerializer
from .servicios import MENSAJE_DESTINO, MENSAJE_PROPIA, ErrorTransferencia, transferir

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