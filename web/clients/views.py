from django.shortcuts import render
from django.http import HttpResponseBadRequest
from django.views.decorators.clickjacking import xframe_options_exempt
from urllib.parse import unquote  # Добавь этот импорт


@xframe_options_exempt
def sbp_payment_page(request):
    """
    Отображает страницу оплаты.
    Декодирует URL, чтобы он стал пригодным для перехода.
    """
    # Получаем закодированный URL из параметров
    raw_url = request.GET.get("url")

    if not raw_url:
        return HttpResponseBadRequest("URL missing".encode("utf-8"))

    # Декодируем его (превращаем %3A в : и %2F в /)
    pay_url = unquote(raw_url)

    return render(request, "sbp_pay.html", {"pay_url": pay_url})
