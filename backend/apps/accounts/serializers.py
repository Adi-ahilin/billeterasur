from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from apps.core.enmascarado import enmascarar_rut, enmascarar_telefono
from rest_framework import serializers

from .models import User
from .validators import normalize_rut, phone_validator, validate_rut


class SerializerEstricto(serializers.Serializer):
    """Rechaza toda clave que no esté declarada como campo.

    DRF descarta en silencio los campos que no conoce. Ese silencio es lo
    que habilita la asignación masiva: el cliente manda campos de más y
    basta con que alguno alcance al modelo para escribir un atributo que
    nadie autorizó. Acá la petición se rechaza completa y se nombra cada
    campo sobrante (RS-04, criterio 2.1.3).
    """

    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            permitidos = {
                nombre for nombre, campo in self.fields.items()
                if not campo.read_only
            }
            sobrantes = set(data.keys()) - permitidos
            if sobrantes:
                raise serializers.ValidationError(
                    {nombre: "Campo no permitido." for nombre in sorted(sobrantes)}
                )
        return super().to_internal_value(data)


class RegistroSerializer(SerializerEstricto):
    """Valida los datos de registro (RF-01). Toda la validación ocurre en el servidor (RS-04)."""

    # Los límites de longitud son solo la primera barrera, contra entradas
    # desmedidas. La regla real la aplican los validadores después de
    # normalizar: normalizar primero y validar después evita que un mismo
    # dato se acepte o se rechace según cómo venga escrito.
    email = serializers.EmailField(max_length=254)
    rut = serializers.CharField(max_length=20, help_text="12345678-5 o 12.345.678-5")
    phone = serializers.CharField(max_length=20, help_text="+56912345678")
    full_name = serializers.CharField(min_length=3, max_length=150)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})
    password2 = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_email(self, value):
        value = value.strip().lower()
        # Nota de seguridad: informar que el correo existe permite enumerar usuarios.
        # Se acepta en el registro por usabilidad; el login no lo hace (RF-02).
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Ya existe una cuenta con este correo.")
        return value

    def validate_rut(self, value):
        try:
            canonico = normalize_rut(value)
            validate_rut(canonico)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages))
        if User.objects.filter(rut=canonico).exists():
            raise serializers.ValidationError("Ya existe una cuenta con este RUT.")
        return canonico

    def validate_phone(self, value):
        value = value.strip().replace(" ", "")
        try:
            phone_validator(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages))
        if User.objects.filter(phone=value).exists():
            raise serializers.ValidationError("Ya existe una cuenta con este teléfono.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError({"password2": "Las contraseñas no coinciden."})
        tentativo = User(
            email=attrs["email"], rut=attrs["rut"],
            phone=attrs["phone"], full_name=attrs["full_name"],
        )
        try:
            validate_password(attrs["password"], tentativo)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        return attrs

    def create(self, validated_data):
        validated_data.pop("password2")
        return User.objects.create_user(**validated_data)


class UsuarioCreadoSerializer(serializers.ModelSerializer):
    """Respuesta mínima: no devuelve RUT ni teléfono (RS-11)."""

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "is_active"]


class LoginSerializer(SerializerEstricto):
    """Credenciales de acceso (RF-02)."""

    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})


class PerfilSerializer(serializers.ModelSerializer):
    """Perfil propio, con el RUT y el teléfono enmascarados.

    Ninguna función de la aplicación necesita el dato completo, así que
    no se entrega completo ni siquiera a su dueño. Enmascarar en el
    borde limita lo que puede escaparse por una respuesta interceptada,
    por un registro mal configurado o por un XSS en el frontend (RS-11).
    """

    rut = serializers.SerializerMethodField()
    phone = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "rut", "phone", "is_active"]

    def get_rut(self, obj):
        return enmascarar_rut(obj.rut)

    def get_phone(self, obj):
        return enmascarar_telefono(obj.phone)