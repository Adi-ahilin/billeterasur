"""Bloqueo temporal por intentos fallidos de autenticación (RS-06).

El límite por IP que aplica DRF frena ráfagas, pero no frena a quien
ataca una cuenta concreta desde varias direcciones. Este contador es
por cuenta y complementa al anterior.

Limitación conocida: el contador vive en la caché de Django, que en
desarrollo es memoria del proceso. Un despliegue con varios procesos
necesita una caché compartida (Redis o equivalente); si no, cada
proceso lleva su propia cuenta y el límite efectivo se multiplica.
Queda registrado como pendiente de despliegue.
"""

from django.core.cache import cache

MAX_INTENTOS = 5
VENTANA_SEGUNDOS = 15 * 60


def _clave(identificador):
    return f"login-fallidos:{identificador.strip().lower()}"


def intentos_fallidos(identificador):
    return cache.get(_clave(identificador), 0)


def esta_bloqueado(identificador):
    return intentos_fallidos(identificador) >= MAX_INTENTOS


def registrar_fallo(identificador):
    clave = _clave(identificador)
    total = cache.get(clave, 0) + 1
    # La ventana se reinicia con cada fallo: quien sigue intentando
    # mantiene el bloqueo vigente.
    cache.set(clave, total, VENTANA_SEGUNDOS)
    return total


def limpiar(identificador):
    """Una autenticación correcta borra el historial de fallos."""
    cache.delete(_clave(identificador))