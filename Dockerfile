FROM python:3.11-slim-bookworm

# Оптимизация Python для Docker
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Создаем пользователя, чтобы не сидеть под root
RUN groupadd -r titan && useradd -r -g titan titan

# Кэшируем установку зависимостей
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Закидываем код внутрь образа
COPY . .

# Права доступа
RUN chown -R titan:titan /app

USER titan

CMD ["python", "main.py"]
