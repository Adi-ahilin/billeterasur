import threading
import uuid
from datetime import timedelta
from decimal import Decimal

from django.core.cache import cache
from django.db import connection
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billetera.models import Cobro, saldo_de
from apps.billetera.servicios import ErrorCobro, ErrorTransferencia, pagar_cobro

from .fabrica import cargar, crear_usuario


class CobroTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.comercio = crear_usuario("22222222-2", nombre="Almacen Soto")
        self.ana = crear_usuario("12345678-5", nombre="Ana Perez")
        cargar(self.ana, "10000")
        self.url_crear = reverse("billetera:cobros")
        self.url_pagar = reverse("billetera:pagar-cobro")

    def crear_cobro(self, monto="3000.00"):
        self.client.force_login(self.comercio)
        respuesta = self.client.post(
            self.url_crear, {"monto": monto}, content_type="application/json"
        )
        self.client.logout()
        return respuesta

    def pagar(self, token, usuario=None):
        self.client.force_login(usuario or self.ana)
        return self.client.post(
            self.url_pagar, {"token": str(token)}, content_type="application/json"
        )

    def test_el_comercio_crea_un_cobro_y_recibe_el_qr(self):
        respuesta = self.crear_cobro()
        self.assertEqual(respuesta.status_code, 201)
        datos = respuesta.json()
        self.assertTrue(datos["qr"].startswith("data:image/png;base64,"))
        self.assertEqual(datos["monto"], "3000.00")

    def test_el_cobro_queda_asociado_al_comercio_que_lo_creo(self):
        token = self.crear_cobro().json()["token"]
        self.assertEqual(Cobro.objects.get(token=token).comercio, self.comercio)

    def test_sin_sesion_no_se_puede_crear_un_cobro(self):
        respuesta = self.client.post(
            self.url_crear, {"monto": "1000.00"}, content_type="application/json"
        )
        self.assertEqual(respuesta.status_code, 403)

    def test_pagar_mueve_el_saldo_y_marca_el_cobro(self):
        token = self.crear_cobro().json()["token"]
        respuesta = self.pagar(token)
        self.assertEqual(respuesta.status_code, 201)
        self.assertEqual(saldo_de(self.ana), Decimal("7000.00"))
        self.assertEqual(saldo_de(self.comercio), Decimal("3000.00"))
        self.assertEqual(Cobro.objects.get(token=token).estado, Cobro.Estado.PAGADO)

    def test_el_mismo_cobro_no_se_puede_pagar_dos_veces(self):
        token = self.crear_cobro().json()["token"]
        self.assertEqual(self.pagar(token).status_code, 201)
        self.assertEqual(self.pagar(token).status_code, 400)
        self.assertEqual(saldo_de(self.ana), Decimal("7000.00"))

    def test_un_cobro_expirado_no_se_puede_pagar(self):
        token = self.crear_cobro().json()["token"]
        cobro = Cobro.objects.get(token=token)
        cobro.expira_en = timezone.now() - timedelta(seconds=1)
        cobro.save(update_fields=["expira_en"])
        self.assertEqual(self.pagar(token).status_code, 400)
        self.assertEqual(saldo_de(self.ana), Decimal("10000.00"))

    def test_el_monto_lo_pone_el_servidor_y_no_el_pagador(self):
        """Mandar un monto en el cuerpo se rechaza, no se ignora en silencio."""
        token = self.crear_cobro("3000.00").json()["token"]
        self.client.force_login(self.ana)
        respuesta = self.client.post(
            self.url_pagar,
            {"token": str(token), "monto": "1.00"},
            content_type="application/json",
        )
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn("monto", respuesta.json())
        self.assertEqual(saldo_de(self.ana), Decimal("10000.00"))

    def test_el_comercio_no_puede_pagar_su_propio_cobro(self):
        token = self.crear_cobro().json()["token"]
        self.assertEqual(self.pagar(token, usuario=self.comercio).status_code, 400)

    def test_saldo_insuficiente_deja_el_cobro_pendiente(self):
        token = self.crear_cobro("99000.00").json()["token"]
        self.assertEqual(self.pagar(token).status_code, 400)
        self.assertEqual(Cobro.objects.get(token=token).estado, Cobro.Estado.PENDIENTE)
        self.assertEqual(saldo_de(self.ana), Decimal("10000.00"))

    def test_un_token_inexistente_se_rechaza(self):
        self.assertEqual(self.pagar(uuid.uuid4()).status_code, 400)

    def test_el_detalle_muestra_el_monto_y_el_comercio_recortado(self):
        token = self.crear_cobro().json()["token"]
        self.client.force_login(self.ana)
        respuesta = self.client.get(reverse("billetera:detalle-cobro", args=[token]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()["monto"], "3000.00")
        self.assertEqual(respuesta.json()["comercio"], "Almacen S.")

    def test_el_detalle_de_un_cobro_pagado_responde_no_disponible(self):
        token = self.crear_cobro().json()["token"]
        self.pagar(token)
        self.client.force_login(self.ana)
        respuesta = self.client.get(reverse("billetera:detalle-cobro", args=[token]))
        self.assertEqual(respuesta.status_code, 404)


class ConcurrenciaCobroTests(TransactionTestCase):
    """Riesgo R4 del analisis: doble cobro del mismo QR."""

    def test_dos_pagos_simultaneos_del_mismo_cobro_prosperan_una_sola_vez(self):
        comercio = crear_usuario("22222222-2", nombre="Almacen Soto")
        ana = crear_usuario("12345678-5", nombre="Ana Perez")
        luis = crear_usuario("9876543-3", nombre="Luis Rojas")
        cargar(ana, "5000")
        cargar(luis, "5000")
        cobro = Cobro.objects.create(comercio=comercio, monto=Decimal("3000.00"))

        partida = threading.Barrier(2)
        resultados = []

        def intentar(pagador):
            partida.wait()
            try:
                pagar_cobro(pagador, cobro.token)
                resultados.append("pagado")
            except (ErrorCobro, ErrorTransferencia) as error:
                resultados.append(error.codigo)
            except Exception as error:
                resultados.append(f"inesperado: {error}")
            finally:
                connection.close()

        hilos = [threading.Thread(target=intentar, args=(p,)) for p in (ana, luis)]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join(timeout=15)

        self.assertEqual(resultados.count("pagado"), 1, resultados)
        self.assertEqual(resultados.count("cobro_usado"), 1, resultados)
        # El comercio recibe el cobro una vez, no dos.
        self.assertEqual(saldo_de(comercio), Decimal("3000.00"))