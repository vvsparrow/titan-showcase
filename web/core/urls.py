from django.contrib import admin
from django.urls import path
from django.views.generic import TemplateView
from clients.views import sbp_payment_page  # ДОБАВИЛИ ИМПОРТ

# Настройки заголовков админки
admin.site.site_header = "Администрирование IPsvn-pay"
admin.site.site_title = "Панель управления IPsvn-pay"
admin.site.index_title = "Добро пожаловать в биллинг IPsvn-pay"

urlpatterns = [
    path("titan-office/", admin.site.urls),
    path("pay/sbp/", sbp_payment_page, name="sbp_payment_page"),  # ДОБАВИЛИ ПУТЬ
    path("", TemplateView.as_view(template_name="index.html"), name="home"),
    path(
        "tariffs/", TemplateView.as_view(template_name="tariffs.html"), name="tariffs"
    ),
    path(
        "contacts/",
        TemplateView.as_view(template_name="contacts.html"),
        name="contacts",
    ),
    path("offer/", TemplateView.as_view(template_name="offer.html"), name="offer"),
    path(
        "privacy/", TemplateView.as_view(template_name="privacy.html"), name="privacy"
    ),
    path("refund/", TemplateView.as_view(template_name="refund.html"), name="refund"),
]
