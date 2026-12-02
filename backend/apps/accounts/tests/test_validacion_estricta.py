"""Validación estricta de entradas (criterio 2.1.3).

Verifica que el servidor rechace los campos que no declaró, en vez de
ignorarlos. Es la defensa contra la asignación masiva.
"""

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User

CLAVE = "billetera-segura-2026"


def payload(**cambios):
    base = {
        "email": "ana@example.com", "rut": "12.345.678-5", "phone": "+56912345678",
        "full_name": "Ana Pérez", "password": CLAVE, "password2": CLAVE,
    }
    base.update(cambios)
    return base


class ValidacionEstrictaTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.url = reverse("accounts:registro")

    def test_rechaza_campo_no_declarado(self):
        r = self.client.post(self.url, payload(sobrante="x"), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("sobrante", r.json())
        self.assertEqual(User.objects.count(), 0)

    def test_rechaza_intento_de_escalar_privilegios(self):
        """Nadie se nombra administrador a sí mismo al registrarse."""
        r = self.client.post(self.url, payload(is_staff=True, is_superuser=True),
                             format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("is_staff", r.json())
        self.assertIn("is_superuser", r.json())
        self.assertEqual(User.objects.count(), 0)

    def test_rechaza_intento_de_activar_la_cuenta(self):
        """La cuenta nace inactiva y el cliente no puede cambiarlo (RF-01)."""
        r = self.client.post(self.url, payload(is_active=True), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("is_active", r.json())

    def test_el_registro_valido_sigue_funcionando(self):
        r = self.client.post(self.url, payload(), format="json")
        self.assertEqual(r.status_code, 201)