from tinkoff import verify_notification, generate_tinkoff_token
from config import config

print("--- SECURITY TEST START ---")

# 1. Эмуляция честного запроса от Банка
data = {
    "TerminalKey": config.TINKOFF_TERMINAL_KEY,
    "OrderId": "777",
    "Amount": "10000",
    "Status": "CONFIRMED"
}

# Банк подписывает данные своим ключом
real_token = generate_tinkoff_token(data)
data["Token"] = real_token

# Проверяем (Должно быть True)
is_valid = verify_notification(data)
print(f"1. Valid Data Check: {is_valid}")

# 2. Эмуляция атаки (Хакер изменил сумму, но не знает пароль)
data["Amount"] = "9999999" 
# Токен остался старым, он не соответствует новой сумме

# Проверяем (Должно быть False)
is_hacked = verify_notification(data)
print(f"2. Hacked Data Check: {is_hacked}")

print("--- SECURITY TEST END ---")
