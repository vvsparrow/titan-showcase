import aiohttp
import base64
import logging
from typing import Optional, Tuple
from config import config

logger = logging.getLogger(__name__)


async def create_paykeeper_invoice(
    amount: float, order_id: int, email: str, client_id: int
) -> Tuple[Optional[str], Optional[str]]:
    """
    Создает стандартный счет в PayKeeper.
    Возвращает прямую ссылку на страницу оплаты.
    """
    server_url = config.PAYKEEPER_SERVER_URL.rstrip("/")
    auth_str = f"{config.PAYKEEPER_USER}:{config.PAYKEEPER_PASSWORD.get_secret_value()}"
    encoded_auth = base64.b64encode(auth_str.encode()).decode()

    headers = {
        "Authorization": f"Basic {encoded_auth}",
        "Content-Type": "application/x-www-form-urlencoded",
    }

    # Используем aiohttp напрямую, это должно убрать ошибку линтера
    async with aiohttp.ClientSession() as session:  # type: ignore
        try:
            # 1. Получаем токен
            async with session.get(
                f"{server_url}/info/settings/token/", headers=headers
            ) as t_resp:
                token_data = await t_resp.json()
                token = token_data.get("token")

            # 2. Создаем инвойс
            payload = {
                "pay_amount": f"{float(amount):.2f}",
                "clientid": str(client_id),
                "orderid": str(order_id),
                "client_email": str(email),
                "service_name": f"Оплата услуг {order_id}",
                "token": token,
            }

            async with session.post(
                f"{server_url}/change/invoice/preview/", data=payload, headers=headers
            ) as response:
                data = await response.json()
                invoice_id = data.get("invoice_id") or data.get("id")

                if invoice_id:
                    # Возвращаем чистую ссылку на счет
                    return f"{server_url}/bill/{invoice_id}/", None

                return None, "Ошибка создания счета"

        except Exception as e:
            logger.error(f"PayKeeper Error: {e}")
            return None, "Технический сбой в модуле оплаты"
