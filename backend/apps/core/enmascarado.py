"""Enmascaramiento de datos personales (criterio 2.1.4).

Se usa en las respuestas de la API y en los registros de actividad. No
es cifrado y no pretende serlo: el objetivo es que el dato completo no
esté disponible donde la aplicación no lo necesita. Lo que no se envía
no se puede interceptar, y lo que no se escribe en un log no se filtra
cuando ese log termina donde no debía.
"""


def enmascarar_rut(rut):
    """12345678-5 -> 12.345.***-*

    Oculta los tres últimos dígitos y el dígito verificador, que son los
    que permiten usar el RUT para identificar o suplantar a una persona.
    """
    if not rut:
        return ""
    cuerpo = rut.split("-")[0]
    if len(cuerpo) < 6:
        return "***-*"
    inicio = cuerpo[:-3]
    if len(inicio) > 3:
        inicio = f"{inicio[:-3]}.{inicio[-3:]}"
    return f"{inicio}.***-*"


def enmascarar_telefono(telefono):
    """+56912345678 -> +569*****678"""
    if not telefono or len(telefono) < 8:
        return "***"
    return f"{telefono[:4]}{'*' * (len(telefono) - 7)}{telefono[-3:]}"


def enmascarar_correo(correo):
    """ana@example.com -> a***@example.com

    Se conserva el dominio porque sirve para investigar un incidente y
    no identifica a la persona por sí solo.
    """
    if not correo or "@" not in correo:
        return "***"
    local, _, dominio = correo.partition("@")
    inicial = local[0] if local else ""
    return f"{inicial}***@{dominio}"

def enmascarar_nombre(nombre: str) -> str:
    """Deja el primer nombre y la inicial del siguiente: Ana Perez -> Ana P.

    Alcanza para que quien envia reconozca a quien le esta enviando, y no
    alcanza para construir un listado de personas a partir de RUT.
    """
    partes = [parte for parte in str(nombre).split() if parte]
    if not partes:
        return ""
    if len(partes) == 1:
        return partes[0]
    return f"{partes[0]} {partes[1][0].upper()}."