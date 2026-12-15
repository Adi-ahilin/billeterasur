import uuid
from decimal import Decimal

from django.core.cache import cache
from django.db.models import Sum
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.billetera.models import Movimiento, saldo_de

from .fabrica import cargar, crear_usuario

class TransferenciaTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.ana = crear_usuario("12345678-5")
        self.luis = crear_usuario("22222222-2")
        cargar(self.ana, "10000")
        self.url = reverse("billetera:transferencias")
        self.client.force_login(self.ana)

    def cuerpo(self, **cambios):
        datos = {
            "rut_destino": self.luis.rut,
            "monto": "2500.00",
            "operacion": str(uuid.uuid4()),
        }
        datos.update(cambios)
        return datos

    def enviar(self, datos):
        return self.client.post(self.url, datos, content_type="application/json")

    def test_transferencia_exitosa_mueve_el_saldo(self):
        respuesta = self.enviar(self.cuerpo())
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(saldo_de(self.ana), Decimal("7500.00"))
        self.assertEqual(saldo_de(self.luis), Decimal("2500.00"))

    def test_los_dos_asientos_de_la_operacion_suman_cero(self):
        datos = self.cuerpo()
        self.enviar(datos)
        total = Movimiento.objects.filter(referencia=datos["operacion"]).aggregate(
            total=Sum("monto")
        )["total"]
        self.assertEqual(total, Decimal("0.00"))

    def test_saldo_insuficiente_no_deja_ningun_movimiento(self):
        respuesta = self.enviar(self.cuerpo(monto="99999.00"))
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(saldo_de(self.ana), Decimal("10000.00"))
        self.assertEqual(Movimiento.objects.filter(cuenta=self.luis).count(), 0)

    def test_monto_cero_se_rechaza(self):
        self.assertEqual(self.enviar(self.cuerpo(monto="0")).status_code, 400)

    def test_monto_negativo_se_rechaza(self):
        self.assertEqual(self.enviar(self.cuerpo(monto="-500")).status_code, 400)

    def test_monto_con_tres_decimales_se_rechaza(self):
        self.assertEqual(self.enviar(self.cuerpo(monto="100.555")).status_code, 400)

    def test_campo_no_declarado_se_rechaza_nombrandolo(self):
        datos = self.cuerpo()
        datos["saldo"] = "999999"
        respuesta = self.enviar(datos)
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("saldo", respuesta.json())

    def test_rut_con_digito_verificador_incorrecto_se_rechaza(self):
        respuesta = self.enviar(self.cuerpo(rut_destino="12345678-9"))
        self.assertEqual(respuesta.status_code, 400)

    def test_destino_inexistente_y_sin_verificar_responden_lo_mismo(self):
        """Si respondieran distinto, la API diria quien tiene cuenta."""
        sin_cuenta = self.enviar(self.cuerpo(rut_destino="9876543-3"))
        pendiente = crear_usuario("11111112-K", activa=False)
        sin_verificar = self.enviar(self.cuerpo(rut_destino=pendiente.rut))
        self.assertEqual(sin_cuenta.status_code, 400)
        self.assertEqual(sin_verificar.status_code, 400)
        self.assertEqual(sin_cuenta.json(), sin_verificar.json())

    def test_no_se_puede_transferir_a_la_propia_cuenta(self):
        respuesta = self.enviar(self.cuerpo(rut_destino=self.ana.rut))
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(saldo_de(self.ana), Decimal("10000.00"))

    def test_sin_sesion_no_se_puede_transferir(self):
        self.client.logout()
        self.assertEqual(self.enviar(self.cuerpo()).status_code, 403)

    def test_la_misma_operacion_dos_veces_descuenta_una_sola_vez(self):
        datos = self.cuerpo()
        primera = self.enviar(datos)
        segunda = self.enviar(datos)
        self.assertEqual(primera.status_code, 201)
        self.assertEqual(segunda.status_code, 200)
        self.assertTrue(segunda.json()["repetida"])
        self.assertEqual(saldo_de(self.ana), Decimal("7500.00"))
        self.assertEqual(
            Movimiento.objects.filter(referencia=datos["operacion"]).count(), 2
        )


class SaldoVistaTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.ana = crear_usuario("12345678-5")
        self.luis = crear_usuario("22222222-2")
        cargar(self.ana, "10000")
        self.client.force_login(self.ana)

    def test_sin_sesion_no_se_puede_consultar_el_saldo(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("billetera:saldo")).status_code, 403)

    def test_la_contraparte_se_entrega_enmascarada(self):
        self.client.post(
            reverse("billetera:transferencias"),
            {
                "rut_destino": self.luis.rut,
                "monto": "2500.00",
                "operacion": str(uuid.uuid4()),
            },
            content_type="application/json",
        )
        respuesta = self.client.get(reverse("billetera:saldo"))
        self.assertNotContains(respuesta, self.luis.rut)
        self.assertIn("*", respuesta.json()["movimientos"][0]["contraparte"])