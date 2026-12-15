from django.urls import path

from . import views

app_name = "billetera"

urlpatterns = [
    path("saldo/", views.SaldoView.as_view(), name="saldo"),
    path("transferencias/", views.TransferenciaView.as_view(), name="transferencias"),
    path("destinatario/", views.DestinatarioView.as_view(), name="destinatario"),
]