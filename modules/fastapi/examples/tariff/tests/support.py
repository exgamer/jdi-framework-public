"""Тестовые ключи и токены JWT, построители данных."""

import base64
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from parking_service.common.currency import Currency
from tests.fakes import StoredTariff

GUARD = "admin-api"


@dataclass(frozen=True)
class Keys:
    private: rsa.RSAPrivateKey
    public_base64: str


def new_keys() -> Keys:
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = private.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    return Keys(private=private, public_base64=base64.b64encode(pem).decode())


def token(keys: Keys, sub: str = "1", guard: str = GUARD, expires_in: timedelta = timedelta(minutes=5)) -> str:
    claims = {"sub": sub, "guardName": guard, "exp": datetime.now(UTC) + expires_in}
    return jwt.encode(claims, keys.private, algorithm="RS256")


def tariff_row(tariff_id: int, partner_id: int = 10, **overrides: object) -> StoredTariff:
    row = StoredTariff(
        id=tariff_id,
        partner_id=partner_id,
        name=f"Тариф {tariff_id}",
        currency=Currency.KZT,
        grace_minutes=15,
        price=500,
    )
    for name, value in overrides.items():
        setattr(row, name, value)
    return row
