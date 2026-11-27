"""Проверка JWT администратора (RS256)."""

import base64
import binascii
from datetime import UTC, datetime

import jwt
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key

from parking_service.domains.identity.admin.dto import TokenClaims
from parking_service.domains.identity.admin.errors import InvalidTokenError

ALGORITHMS = ("RS256",)  # одно семейство: HS с публичным ключом и `none` не принимаются


class JwtKeyError(ValueError):
    """Публичный ключ из настроек не разбирается — сервис не стартует."""


def load_public_key(key_base64: str) -> RSAPublicKey:
    """RSA-ключ из PEM в base64 (`JWT_PUBLIC_KEY_BASE64`)."""
    try:
        key = load_pem_public_key(base64.b64decode(key_base64, validate=True))
    except (binascii.Error, ValueError) as err:
        raise JwtKeyError("JWT_PUBLIC_KEY_BASE64: not a base64 PEM public key") from err
    if not isinstance(key, RSAPublicKey):
        raise JwtKeyError("JWT_PUBLIC_KEY_BASE64: not an RSA key")
    return key


class JwtTokenVerifier:
    """Подпись RS256 по списку разрешённых алгоритмов, `exp` и `sub` обязательны, допуск часов — из настроек;
    `sub` — положительное целое строкой.

    Author: First Last <name@example.com>
    """

    def __init__(self, key: RSAPublicKey, leeway_seconds: int) -> None:
        self._key = key
        self._leeway = leeway_seconds

    def verify(self, raw_token: str) -> TokenClaims:
        try:
            claims = jwt.decode(
                raw_token, self._key, algorithms=ALGORITHMS, leeway=self._leeway, options={"require": ["exp", "sub"]}
            )
        except jwt.PyJWTError as err:
            raise InvalidTokenError(f"jwt: {type(err).__name__}") from err
        sub, guard, exp = claims.get("sub"), claims.get("guardName"), claims.get("exp")
        if not isinstance(sub, str) or not (sub.isascii() and sub.isdigit()) or int(sub) <= 0:
            raise InvalidTokenError("jwt: sub is not a positive integer")
        if not isinstance(guard, str) or not isinstance(exp, int):
            raise InvalidTokenError("jwt: guardName or exp missing")
        return TokenClaims(admin_id=int(sub), guard_name=guard, expires_at=datetime.fromtimestamp(exp, UTC))
