import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model

from apps.billetera.models import Movimiento

CLAVE = "Clave-De-Prueba-2026"


def crear_usuario(rut, activa=True, nombre=None):
    """Cuenta ficticia. Los RUT son validos pero no corresponden a personas."""
    Usuario = get_user_model()
    digitos = "".join(c for c in rut if c.isdigit())[:8].ljust(8, "0")
    usuario = Usuario.objects.create_user(
        email=f"persona{digitos}@example.com",
        password=CLAVE,
        rut=rut,
        phone=f"+569{digitos}",
        full_name=nombre or f"Persona {digitos[:4]}",
    )
    if usuario.is_active != activa:
        usuario.is_active = activa
        usuario.save(update_fields=["is_active"])
    return usuario


def cargar(usuario, monto):
    return Movimiento.objects.create(
        cuenta=usuario,
        tipo=Movimiento.Tipo.CARGA,
        monto=Decimal(monto),
        referencia=uuid.uuid4(),
    )