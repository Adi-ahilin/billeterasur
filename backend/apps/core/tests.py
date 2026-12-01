"""Cabeceras de seguridad: verifica que el middleware propio las aplique."""

from django.test import TestCase
from django.urls import reverse


class CabecerasSeguridadTests(TestCase):
    """Criterio 2.1.4 — las cabeceras no se declaran, se demuestran."""

    def test_cabeceras_presentes_en_toda_respuesta(self):
        r = self.client.get("/admin/login/")
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.assertEqual(r["X-Frame-Options"], "DENY")
        self.assertEqual(r["Referrer-Policy"], "same-origin")
        self.assertIn("camera=()", r["Permissions-Policy"])

    def test_politica_de_contenido_restrictiva(self):
        csp = self.client.get("/admin/login/")["Content-Security-Policy"]
        self.assertIn("default-src 'self'", csp)
        self.assertIn("frame-ancestors 'none'", csp)
        self.assertIn("object-src 'none'", csp)
        # Los scripts en línea no están permitidos: la concesión de
        # 'unsafe-inline' alcanza solo a los estilos del panel de Django.
        self.assertNotIn("script-src 'self' 'unsafe-inline'", csp)

    def test_la_api_no_queda_en_cache(self):
        """Ninguna respuesta de la API se guarda en el navegador (RS-11)."""
        r = self.client.get(reverse("accounts:registro"))
        self.assertEqual(r["Cache-Control"], "no-store")

class SecurityTxtTests(TestCase):
    """El canal de reporte existe y responde (ASC-20)."""

    def test_responde_texto_plano(self):
        r = self.client.get("/.well-known/security.txt")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r["Content-Type"].startswith("text/plain"))

    def test_declara_contacto_y_vencimiento(self):
        cuerpo = self.client.get("/.well-known/security.txt").content.decode()
        self.assertIn("Contact:", cuerpo)
        self.assertIn("Expires:", cuerpo)        