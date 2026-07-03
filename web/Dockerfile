FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Создаем пользователя заранее
RUN useradd -m djangouser

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копируем файлы и сразу назначаем владельца
COPY --chown=djangouser:djangouser . .

# Выставляем права на папку
RUN chmod -R 755 /app

RUN DJANGO_SECRET_KEY=collectstatic_only DATABASE_URL=sqlite:///:memory: python manage.py collectstatic --noinput

USER djangouser

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
