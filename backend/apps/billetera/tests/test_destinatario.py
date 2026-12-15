from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from .fabrica import crear_usuario


class DestinatarioTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.ana = crear_usuario("12345678-5")
        self.luis = crear_usuario("22222222-2", nombre="Luis Soto")
        self.url = reverse("billetera:destinatario")
        self.client.force_login(self.ana) 

    def consultar(self, rut):
        return self.client.get(self.url, {"rut": rut})

    def test_entrega_el_nombre_recortado_y_el_rut_enmascarado(self):
        respuesta = self.consultar(self.luis.rut)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["nombre"], "Luis S.")
        self.assertIn("*", respuesta.json()["rut"])

    def test_no_entrega_el_nombre_ni_el_rut_completos(self):
        respuesta = self.consultar(self.luis.rut)
        self.assertNotContains(respuesta, self.luis.full_name)
        self.assertNotContains(respuesta, self.luis.rut)

    def test_cuenta_inexistente_y_sin_verificar_responden_lo_mismo(self):
        """Si respondieran distinto, la consulta diria quien tiene cuenta."""
        sin_cuenta = self.consultar("9876543-3")
        pendiente = crear_usuario("11111112-K", activa=False)
        sin_verificar = self.consultar(pendiente.rut)
        self.assertEqual(sin_cuenta.status_code, 404)
        self.assertEqual(sin_verificar.status_code, 404)
        self.assertEqual(sin_cuenta.json(), sin_verificar.json())

    def test_rut_invalido_se_distingue_de_rut_no_registrado(self):
        """El digito verificador es aritmetica: decirlo no filtra nada."""
        self.assertEqual(self.consultar("12345678-9").status_code, 400)
        self.assertEqual(self.consultar("9876543-3").status_code, 404)

    def test_la_propia_cuenta_se_rechaza(self):
        self.assertEqual(self.consultar(self.ana.rut).status_code, 400)

    def test_sin_sesion_no_se_puede_consultar(self):
        self.client.logout()
        self.assertEqual(self.consultar(self.luis.rut).status_code, 403)

    def test_el_limite_por_hora_corta_la_enumeracion(self):
        for _ in range(20):
            self.consultar(self.luis.rut)
        self.assertEqual(self.consultar(self.luis.rut).status_code, 429)