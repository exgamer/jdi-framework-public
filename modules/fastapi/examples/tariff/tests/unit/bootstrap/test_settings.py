import pytest

from parking_service.bootstrap.settings import SettingsError, load_settings
from tests.support import new_keys

REQUIRED = ("DATABASE_URL", "JWT_PUBLIC_KEY_BASE64", "JWT_GUARD_NAME", "CITYPARKING_BASE_URL")


def test_every_missing_setting_is_listed_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in REQUIRED:
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(SettingsError) as caught:
        load_settings()

    assert all(name in str(caught.value) for name in REQUIRED)


def test_database_url_gets_the_async_driver_and_stays_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgres://parking:secret@db:5432/parking")
    monkeypatch.setenv("JWT_PUBLIC_KEY_BASE64", new_keys().public_base64)
    monkeypatch.setenv("JWT_GUARD_NAME", "admin-api")
    monkeypatch.setenv("CITYPARKING_BASE_URL", "http://registry:8091")

    settings = load_settings()

    assert settings.database_url.get_secret_value() == "postgresql+asyncpg://parking:secret@db:5432/parking"
    assert "secret" not in repr(settings)


def test_broken_jwt_key_is_a_settings_problem(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgres://db/parking")
    monkeypatch.setenv("JWT_PUBLIC_KEY_BASE64", "bm90IGEga2V5")
    monkeypatch.setenv("JWT_GUARD_NAME", "admin-api")
    monkeypatch.setenv("CITYPARKING_BASE_URL", "http://registry:8091")

    with pytest.raises(SettingsError, match="JWT_PUBLIC_KEY_BASE64"):
        load_settings()
