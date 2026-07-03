import aiohttp
import asyncio
from tinkoff import generate_tinkoff_token
from config import config

# Данные, которые мы хотим "подтвердить"
# ID заказа берем из твоих логов (Заказ #1)
PAYLOAD = {
    "TerminalKey": config.TINKOFF_TERMINAL_KEY,
    "OrderId": "1",           # Тот самый заказ, который ты создал кнопкой
    "Success": "true",
    "Status": "CONFIRMED",
    "PaymentId": "999999",
    "Amount": "190000",       # 1900 руб в копейках
    "ErrorCode": "0"
}

# Подписываем запрос нашим ключом (чтобы бот поверил)
token = generate_tinkoff_token(PAYLOAD)
PAYLOAD["Token"] = token

async def send_fake_webhook():
    url = "http://localhost:8000/pay/notification"
    
    print(f"📡 Отправляю Fake Webhook на {url}...")
    print(f"📦 Данные: {PAYLOAD}")
    
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=PAYLOAD) as resp:
            print(f"📩 Ответ сервера: {resp.status} {await resp.text()}")

if __name__ == "__main__":
    asyncio.run(send_fake_webhook())
