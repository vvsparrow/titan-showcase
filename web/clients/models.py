from django.db import models


class Users(models.Model):
    STATUS_CHOICES = [
        ("active", "Активен"),
        ("blocked", "Заблокирован"),
    ]
    tg_id = models.BigIntegerField(primary_key=True, verbose_name="Telegram ID")
    client_id = models.BigIntegerField(
        unique=True, blank=True, null=True, verbose_name="Клиент ID"
    )
    balance = models.IntegerField(blank=True, null=True, verbose_name="Баланс")
    tariff_price = models.IntegerField(blank=True, null=True, verbose_name="Тариф")
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        blank=True,
        null=True,
        verbose_name="Статус",
    )

    owner_id = models.BigIntegerField(
        blank=True, null=True, verbose_name="ID владельца"
    )
    email = models.CharField(
        max_length=255, blank=True, null=True, verbose_name="Email"
    )
    phone = models.CharField(
        max_length=20, blank=True, null=True, verbose_name="Телефон"
    )
    address = models.TextField(blank=True, null=True, verbose_name="Адрес")
    comment = models.TextField(blank=True, null=True, verbose_name="Комментарий")
    equipment = models.TextField(blank=True, null=True, verbose_name="Оборудование")
    name = models.TextField(blank=True, null=True, verbose_name="Имя")

    def __str__(self):
        return f"Клиент ID: {self.client_id or 'Не назначен'}"

    class Meta:
        managed = False
        db_table = "users"
        verbose_name = "клиент"
        verbose_name_plural = "клиенты"


class Payments(models.Model):
    # Варианты для статуса платежа
    STATUS_CHOICES = [
        ("success", "Успешно"),
        ("pending", "В ожидании"),
        ("fail", "Ошибка"),
        ("manual_success", "Внесено вручную"),
    ]

    # Варианты для способа оплаты
    METHOD_CHOICES = [
        ("sbp", "СБП (QR-код)"),
        ("card", "Карта"),
        ("cash", "Наличные"),
    ]
    id = models.AutoField(primary_key=True, verbose_name="ID")
    user_tg = models.ForeignKey(
        Users, models.DO_NOTHING, blank=True, null=True, verbose_name="Клиент"
    )
    amount = models.IntegerField(blank=True, null=True, verbose_name="Сумма")
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        blank=True,
        null=True,
        verbose_name="Статус",
    )

    created_at = models.DateTimeField(blank=True, null=True, verbose_name="Дата оплаты")
    method = models.CharField(
        max_length=20,
        choices=METHOD_CHOICES,
        blank=True,
        null=True,
        verbose_name="Способ оплаты",
    )

    def __str__(self):
        return f"Платёж №{self.id} на {self.amount} руб."

    class Meta:
        managed = False
        db_table = "payments"
        verbose_name = "платёж"
        verbose_name_plural = "платежи"
