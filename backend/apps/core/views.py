"""Rutas de uso general de la aplicación."""

from django.http import HttpResponse

# RFC 9116. Este archivo no corrige ninguna vulnerabilidad: abre un canal
# para que quien encuentre una pueda avisarnos en privado en vez de
# publicarla o venderla (ASC-20, ISO/IEC 29147).
SECURITY_TXT = """\
Contact: mailto:seguridad@billeterasur.cl
Expires: 2027-06-30T23:59:00.000Z
Preferred-Languages: es, en
Policy: https://github.com/Adi-ahilin/billeterasur/blob/main/SECURITY.md
"""


def security_txt(request):
    return HttpResponse(SECURITY_TXT, content_type="text/plain; charset=utf-8")