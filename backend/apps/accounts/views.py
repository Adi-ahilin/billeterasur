import logging

from django.contrib.auth import authenticate, login, logout
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from .models import User

from apps.core.enmascarado import enmascarar_correo

from .bloqueo import VENTANA_SEGUNDOS, esta_bloqueado, limpiar, registrar_fallo
from .serializers import (
    LoginSerializer,
    PerfilSerializer,
    RegistroSerializer,
    UsuarioCreadoSerializer,
)

logger = logging.getLogger("seguridad")

# Un solo mensaje para credencial incorrecta, cuenta inexistente y cuenta
# inactiva. Distinguirlos le confirmaría al atacante qué correos están
# registrados, que es el primer paso de un ataque dirigido (RF-02).
MENSAJE_GENERICO = "Correo o contraseña incorrectos."
MENSAJE_BLOQUEO = "Demasiados intentos fallidos. Intenta nuevamente más tarde."
MENSAJE_SIN_VERIFICAR = (
    "Tu cuenta existe pero todavía no está verificada. "
    "Revisa tu correo y tu teléfono para activarla."
)


class RegistroView(APIView):
    """Crea una cuenta inactiva hasta verificar correo y teléfono (RF-01)."""

    permission_classes = [AllowAny]   # el resto de la API exige sesión (RS-03)
    throttle_scope = "registro"       # limita ráfagas de registro (RS-06)

    def post(self, request):
        serializer = RegistroSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        logger.info("cuenta creada id=%s", user.id)
        datos = UsuarioCreadoSerializer(user).data
        datos["mensaje"] = "Cuenta creada. Verifica tu correo y tu teléfono para activarla."
        return Response(datos, status=status.HTTP_201_CREATED)

@method_decorator(ensure_csrf_cookie, name="dispatch")
class LoginView(APIView):
    """Inicia sesión y entrega una cookie de sesión (RF-02)."""

    permission_classes = [AllowAny]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        password = serializer.validated_data["password"]

        if esta_bloqueado(email):
            logger.warning("login bloqueado correo=%s", enmascarar_correo(email))
            respuesta = Response({"detail": MENSAJE_BLOQUEO},
                                 status=status.HTTP_429_TOO_MANY_REQUESTS)
            respuesta["Retry-After"] = str(VENTANA_SEGUNDOS)
            return respuesta

        user = authenticate(request, username=email, password=password)

        if user is None:
            # authenticate() devuelve None tanto si la credencial es incorrecta
            # como si la cuenta está inactiva, y el mensaje genérico existe para
            # que nadie pueda averiguar qué correos están registrados. Pero quien
            # ya acertó la contraseña no está enumerando: ya tiene la credencial.
            # Decirle a esa persona que falta verificar su cuenta no le entrega
            # nada nuevo, y le evita buscar un problema en su contraseña que no
            # existe.
            cuenta = User.objects.filter(email=email).first()
            if cuenta is not None and cuenta.check_password(password):
                logger.info("login rechazado por cuenta sin verificar usuario=%s", cuenta.id)
                return Response({"detail": MENSAJE_SIN_VERIFICAR},
                                status=status.HTTP_403_FORBIDDEN)

            total = registrar_fallo(email)
            # Nunca se registra la contraseña probada, ni siquiera fallida.
            logger.warning("login fallido correo=%s intentos=%s",
                           enmascarar_correo(email), total)
            return Response({"detail": MENSAJE_GENERICO},
                            status=status.HTTP_401_UNAUTHORIZED)

        limpiar(email)
        # login() rota el identificador de sesión. Una sesión que el
        # atacante haya fijado en el navegador de la víctima antes de
        # autenticar deja de servirle (CWE-384, fijación de sesión).
        login(request, user)
        logger.info("login correcto usuario=%s", user.id)
        return Response(PerfilSerializer(user).data, status=status.HTTP_200_OK)


class LogoutView(APIView):
    """Cierra la sesión en el servidor, no solo en el navegador."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        usuario_id = request.user.id
        logout(request)
        logger.info("logout usuario=%s", usuario_id)
        return Response(status=status.HTTP_204_NO_CONTENT)

@method_decorator(ensure_csrf_cookie, name="dispatch")
class PerfilView(APIView):
    """Datos de la propia cuenta y de ninguna otra."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        # El objeto se toma de la sesión, nunca de un identificador que
        # venga en la petición: así no existe el parámetro que habría que
        # comprobar, y la ruta no puede sufrir IDOR.
        return Response(PerfilSerializer(request.user).data)