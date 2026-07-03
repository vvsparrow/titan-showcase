from django.contrib import admin
from .models import Users, Payments


@admin.register(Users)
class UsersAdmin(admin.ModelAdmin):
    # 1. Настройка общей таблицы (4 поля)
    list_display = ("client_id", "status", "tariff_price", "phone")

    # 2. Настройка карточки (порядок сверху вниз, без client_id)
    fields = (
        "status",
        "tariff_price",
        "phone",
        "email",
        "name",
        "address",
        "comment",
        "equipment",
        "tg_id",
        "owner_id",
    )

    class Media:
        css = {"all": ("css/admin_custom.css",)}

    # 3. Поиск (по ID клиента, по имени и по телефону)
    search_fields = ("client_id", "tg_id", "name", "phone", "equipment")

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        if request.user.groups.filter(name="Owner").exists():
            return qs.filter(client_id__gte=2000, client_id__lt=4000)
        if request.user.groups.filter(name="Partner").exists():
            return qs.filter(client_id__gte=4000, client_id__lt=6000)
        return qs.none()


@admin.register(Payments)
class PaymentsAdmin(admin.ModelAdmin):
    # 1. Столбцы: Дата, ID клиента, Сумма, Статус
    list_display = ("created_at", "get_client_id", "amount", "status")

    # 2. Фильтры справа (удобно для бухгалтерии)
    list_filter = ("status", "method", "created_at")

    # 3. Поиск (можно искать платежи по ID клиента и имени)
    search_fields = ("user_tg__client_id", "user_tg__name")

    # 4. Навигация по датам сверху таблицы
    date_hierarchy = "created_at"

    @admin.display(description="Клиент ID")
    def get_client_id(self, obj):
        return obj.user_tg.client_id

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        if request.user.is_superuser:
            return qs
        if request.user.groups.filter(name="Owner").exists():
            # Фильтруем платежи клиентов владельца через связь user_tg
            return qs.filter(user_tg__client_id__gte=2000, user_tg__client_id__lt=4000)
        if request.user.groups.filter(name="Partner").exists():
            # Фильтруем платежи клиентов партнера
            return qs.filter(user_tg__client_id__gte=4000, user_tg__client_id__lt=6000)
        return qs.none()

    class Media:
        css = {"all": ("css/admin_custom.css",)}
