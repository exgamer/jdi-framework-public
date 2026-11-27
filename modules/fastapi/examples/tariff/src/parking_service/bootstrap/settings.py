"""Настройки сервиса из окружения: читаются один раз при старте; обязательные — без умолчаний, ошибки — все сразу."""

from enum import StrEnum
from typing import Annotated

from pydantic import Field, HttpUrl, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from parking_service.infrastructure.jwt.identity.admin.verifier import load_public_key

ASYNC_SCHEMES = {"postgres://": "postgresql+asyncpg://", "postgresql://": "postgresql+asyncpg://"}


class LogLevel(StrEnum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class SettingsError(Exception):
    """Настройки не прошли проверку: в тексте — все проблемы, по строке на переменную."""


def async_driver_url(value: SecretStr) -> SecretStr:
    """`postgres://…` и `postgresql://…` — драйвер asyncpg; другой драйвер в схеме — ошибка."""
    url = value.get_secret_value()
    for prefix, async_prefix in ASYNC_SCHEMES.items():
        if url.startswith(prefix):
            return SecretStr(async_prefix + url.removeprefix(prefix))
    if not url.startswith("postgresql+asyncpg://"):
        raise ValueError("expected postgres://, postgresql:// or postgresql+asyncpg://")
    return value


def problems_of(err: ValidationError) -> str:
    """По строке на переменную окружения; значения не печатаются (секреты)."""
    return "\n".join(
        f"{'.'.join(str(p) for p in e['loc']).upper()}: {e['msg']}" for e in err.errors(include_input=False)
    )


class MigrationSettings(BaseSettings):
    """Настройки запуска миграций: только БД."""

    model_config = SettingsConfigDict(frozen=True, extra="ignore", case_sensitive=False)

    database_url: SecretStr

    @field_validator("database_url")
    @classmethod
    def async_driver(cls, value: SecretStr) -> SecretStr:
        return async_driver_url(value)


class Settings(BaseSettings):
    """Все настройки сервиса: секреты — `SecretStr` (не печатаются в repr и лог), URL — нормализован при чтении.

    Author: First Last <name@example.com>
    """

    model_config = SettingsConfigDict(frozen=True, extra="ignore", case_sensitive=False)

    log_level: LogLevel = LogLevel.INFO
    swagger_enabled: bool = False

    database_url: SecretStr
    database_pool_size: Annotated[int, Field(ge=1, le=200)] = 10
    database_max_overflow: Annotated[int, Field(ge=0, le=200)] = 5
    database_pool_timeout_seconds: Annotated[float, Field(gt=0, le=60)] = 5
    database_pool_recycle_seconds: Annotated[int, Field(ge=60)] = 1800
    database_connect_timeout_seconds: Annotated[float, Field(gt=0, le=60)] = 5
    database_statement_timeout_ms: Annotated[int, Field(gt=0, le=600_000)] = 5000

    jwt_public_key_base64: Annotated[str, Field(min_length=1)]
    jwt_guard_name: Annotated[str, Field(min_length=1)]
    jwt_leeway_seconds: Annotated[int, Field(ge=0, le=300)] = 30

    cityparking_base_url: HttpUrl
    cityparking_timeout_seconds: Annotated[float, Field(gt=0, le=60)] = 5

    @field_validator("database_url")
    @classmethod
    def async_driver(cls, value: SecretStr) -> SecretStr:
        return async_driver_url(value)

    @field_validator("jwt_public_key_base64")
    @classmethod
    def rsa_key(cls, value: str) -> str:
        load_public_key(value)
        return value


def load_settings() -> Settings:
    """Настройки из окружения; проблема — `SettingsError` со всеми проблемами (значения секретов не печатаются)."""
    try:
        return Settings()  # поля — из окружения (плагин mypy pydantic: у BaseSettings аргументы необязательны)
    except ValidationError as err:
        raise SettingsError("invalid settings:\n" + problems_of(err)) from err


def load_migration_settings() -> MigrationSettings:
    try:
        return MigrationSettings()
    except ValidationError as err:
        raise SettingsError("invalid settings:\n" + problems_of(err)) from err
