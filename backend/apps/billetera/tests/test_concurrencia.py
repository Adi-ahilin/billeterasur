import threading
import uuid
from decimal import Decimal

from django.db import connection
from django.test import TransactionTestCase

from apps.billetera.models import saldo_de
from apps.billetera.servicios import ErrorTransferencia, transferir

from .fabrica import cargar, crear_usuario


class ConcurrenciaTests(TransactionTestCase):
    """Control del riesgo R4: doble gasto por condicion de carrera.

    Hereda de TransactionTestCase y no de TestCase porque los dos hilos
    necesitan ver los datos que confirma el otro, y TestCase envuelve cada
    prueba en una transaccion que lo impediria.
    """

    def test_dos_envios_simultaneos_del_saldo_completo_prosperan_una_sola_vez(self):
        ana = crear_usuario("12345678-5")
        luis = crear_usuario("22222222-2")
        cargar(ana, "1000")

        partida = threading.Barrier(2)
        resultados = []

        def intentar():
            partida.wait()
            try:
                transferir(ana, luis.rut, Decimal("1000.00"), uuid.uuid4())
                resultados.append("realizada")
            except ErrorTransferencia as error:
                resultados.append(error.codigo)
            except Exception as error:
                resultados.append(f"inesperado: {error}")
            finally:
                connection.close()

        hilos = [threading.Thread(target=intentar) for _ in range(2)]
        for hilo in hilos:
            hilo.start()
        for hilo in hilos:
            hilo.join(timeout=15)

        self.assertEqual(resultados.count("realizada"), 1, resultados)
        self.assertEqual(resultados.count("saldo_insuficiente"), 1, resultados)
        self.assertEqual(saldo_de(ana), Decimal("0.00"))
        self.assertEqual(saldo_de(luis), Decimal("1000.00"))