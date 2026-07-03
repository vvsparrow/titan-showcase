import logging
from typing import Optional, Tuple
from paykeeper import create_paykeeper_invoice
import database

logger = logging.getLogger(__name__)


async def get_sbp_payload(
    user_tg_id: int, amount: int, email: str, client_id: int
) -> Tuple[Optional[str], Optional[str]]:
    """
    Регистрирует платеж в локальной БД и запрашивает ссылку на оплату у PayKeeper.
    """
    try:
        # 1. Запись в нашу БД для получения уникального order_id
        order_id = await database.create_payment_record(user_tg_id, amount)
        if not order_id:
            return None, "Ошибка создания записи в базе данных"

        # 2. Запрос счета у PayKeeper (теперь передаем client_id)
        invoice_url, error = await create_paykeeper_invoice(
            amount=float(amount), order_id=order_id, email=email, client_id=client_id
        )

        if error:
            logger.error(f"PayKeeper Invoice Error: {error}")
            return None, error

        if invoice_url:
            return invoice_url, None

        return None, "Банк не вернул ссылку на оплату"

    except Exception as e:
        logger.error(f"Payment Module Error: {e}")
        return None, "Технический сбой в модуле оплаты"
