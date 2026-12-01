"""Cabeceras de seguridad que Django no incluye por defecto."""


class CabecerasSeguridadMiddleware:
    """Agrega CSP, Permissions-Policy y control de caché a cada respuesta.

    Se usa setdefault para no pisar una cabecera que una vista haya
    definido a propósito.
    """

    # 'unsafe-inline' solo se concede a los estilos, porque el panel de
    # administración de Django los necesita. No habilita ejecución de
    # scripts: script-src sigue restringido al propio origen.
    CSP = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'; "
        "object-src 'none'"
    )

    PERMISSIONS = "geolocation=(), microphone=(), camera=(), payment=(), usb=()"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault("Content-Security-Policy", self.CSP)
        response.setdefault("Permissions-Policy", self.PERMISSIONS)
        response.setdefault("Cross-Origin-Resource-Policy", "same-origin")

        # Los datos de una billetera no se guardan en caché intermedia
        # ni en el disco del navegador (RS-11).
        if request.path.startswith("/api/"):
            response["Cache-Control"] = "no-store"
            response["Pragma"] = "no-cache"

        return response