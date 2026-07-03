from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    BOT_TOKEN: SecretStr
    DB_URL: str
    WEB_DOMAIN: str

    # Настройки PayKeeper (ВТБ)
    PAYKEEPER_SERVER_URL: str
    PAYKEEPER_SECRET_KEY: SecretStr
    PAYKEEPER_USER: str
    PAYKEEPER_PASSWORD: SecretStr

    ADMIN_ID: int
    PARTNER_ID: int

    TAXATION: str = "usn_income"

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )


# Создаем объект настроек
config = Settings()  # type: ignore
