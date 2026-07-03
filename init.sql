CREATE TABLE IF NOT EXISTS users (
    tg_id BIGINT PRIMARY KEY,           -- Телеграм ID пользователя
    client_id INTEGER UNIQUE,           -- ID клиента
    balance INTEGER DEFAULT 0,          -- Баланс (рубли)
    tariff_price INTEGER DEFAULT 0,     -- Тариф (рубли)
    phone VARCHAR(20),                  -- Номер телефона
    email VARCHAR(255),                 -- Почта
    status VARCHAR(20) DEFAULT 'active'  -- Статус
);
