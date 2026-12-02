"""Autenticación y sesiones seguras (criterio 2.1.4)."""

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User

CLAVE = "billetera-segura-2026"


class LoginTests(TestCase):
    def setUp(self):
        cache.clear()  # el bloqueo por intentos vive en la caché
        self.client = APIClient()
        self.url_login = reverse("accounts:login")
        self.url_logout = reverse("accounts:logout")
        self.url_perfil = reverse("accounts:perfil")
        self.user = User.objects.create_user(
            email="ana@example.com", rut="12345678-5", phone="+56912345678",
            full_name="Ana Pérez", password=CLAVE,
        )
        self.user.is_active = True
        self.user.save()

    def credenciales(self, **cambios):
        datos = {"email": "ana@example.com", "password": CLAVE}
        datos.update(cambios)
        return datos

    def test_login_correcto(self):
        r = self.client.post(self.url_login, self.credenciales(), format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["email"], "ana@example.com")

    def test_la_cookie_de_sesion_no_la_puede_leer_javascript(self):
        self.client.post(self.url_login, self.credenciales(), format="json")
        cookie = self.client.cookies[settings.SESSION_COOKIE_NAME]
        self.assertTrue(cookie["httponly"])

    def test_el_identificador_de_sesion_rota_al_autenticar(self):
        """Defensa contra fijación de sesión (CWE-384)."""
        sesion = self.client.session
        sesion["marca"] = "antes"
        sesion.save()
        clave_previa = sesion.session_key
        self.client.cookies[settings.SESSION_COOKIE_NAME] = clave_previa

        r = self.client.post(self.url_login, self.credenciales(), format="json")

        self.assertEqual(r.status_code, 200)
        self.assertNotEqual(self.client.session.session_key, clave_previa)

    def test_credencial_incorrecta_y_correo_inexistente_responden_igual(self):
        """No se puede averiguar qué correos están registrados (RF-02)."""
        a = self.client.post(self.url_login, self.credenciales(password="otra-clave-larga"),
                             format="json")
        cache.clear()
        b = self.client.post(self.url_login,
                             self.credenciales(email="nadie@example.com"), format="json")
        self.assertEqual(a.status_code, 401)
        self.assertEqual(b.status_code, 401)
        self.assertEqual(a.json(), b.json())

    def test_cuenta_sin_verificar_con_clave_correcta_recibe_mensaje_util(self):
        """Quien ya acertó la contraseña no está enumerando usuarios."""
        self.user.is_active = False
        self.user.save()
        r = self.client.post(self.url_login, self.credenciales(), format="json")
        self.assertEqual(r.status_code, 403)
        self.assertIn("verificada", r.json()["detail"])

    def test_cuenta_sin_verificar_con_clave_incorrecta_responde_generico(self):
        """Sin la contraseña correcta no se revela que la cuenta existe."""
        self.user.is_active = False
        self.user.save()
        r = self.client.post(self.url_login,
                             self.credenciales(password="clave-equivocada"),
                             format="json")
        self.assertEqual(r.status_code, 401)
        self.assertNotIn("verificada", r.json()["detail"])

    def test_se_bloquea_tras_cinco_intentos_fallidos(self):
        for _ in range(5):
            r = self.client.post(self.url_login,
                                 self.credenciales(password="clave-equivocada"),
                                 format="json")
            self.assertEqual(r.status_code, 401)

        sexto = self.client.post(self.url_login, self.credenciales(), format="json")
        self.assertEqual(sexto.status_code, 429)
        self.assertIn("Retry-After", sexto)

    def test_perfil_exige_sesion(self):
        r = self.client.get(self.url_perfil)
        self.assertIn(r.status_code, (401, 403))

    def test_el_perfil_entrega_el_rut_enmascarado(self):
        self.client.post(self.url_login, self.credenciales(), format="json")
        cuerpo = self.client.get(self.url_perfil).json()
        self.assertEqual(cuerpo["rut"], "12.345.***-*")
        self.assertNotIn("12345678", cuerpo["rut"])
        self.assertEqual(cuerpo["phone"], "+569*****678")

    def test_logout_cierra_la_sesion(self):
        self.client.post(self.url_login, self.credenciales(), format="json")
        self.assertEqual(self.client.post(self.url_logout).status_code, 204)
        self.assertIn(self.client.get(self.url_perfil).status_code, (401, 403))