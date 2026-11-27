import base64
import hashlib
import hmac
import json
from datetime import UTC, datetime, timedelta

import pytest

from parking_service.domains.identity.admin.errors import InvalidTokenError
from parking_service.infrastructure.jwt.identity.admin.verifier import JwtKeyError, JwtTokenVerifier, load_public_key
from tests.support import Keys, new_keys, token


@pytest.fixture(scope="module")
def keys() -> Keys:
    return new_keys()


def verifier(keys: Keys, leeway: int = 0) -> JwtTokenVerifier:
    return JwtTokenVerifier(load_public_key(keys.public_base64), leeway)


def test_valid_token_gives_the_admin_and_guard(keys: Keys) -> None:
    claims = verifier(keys).verify(token(keys, sub="42"))

    assert claims.admin_id == 42
    assert claims.guard_name == "admin-api"


def test_expired_token_is_refused(keys: Keys) -> None:
    with pytest.raises(InvalidTokenError):
        verifier(keys).verify(token(keys, expires_in=timedelta(seconds=-60)))


def test_token_of_another_key_is_refused(keys: Keys) -> None:
    with pytest.raises(InvalidTokenError):
        verifier(keys).verify(token(new_keys()))


def test_hs256_signed_with_the_public_key_is_refused(keys: Keys) -> None:
    def part(data: dict[str, object]) -> bytes:
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=")

    exp = int((datetime.now(UTC) + timedelta(minutes=5)).timestamp())
    signing = part({"alg": "HS256", "typ": "JWT"}) + b"." + part({"sub": "1", "guardName": "admin-api", "exp": exp})
    signature = hmac.new(base64.b64decode(keys.public_base64), signing, hashlib.sha256).digest()
    forged = (signing + b"." + base64.urlsafe_b64encode(signature).rstrip(b"=")).decode()

    with pytest.raises(InvalidTokenError):
        verifier(keys).verify(forged)


def test_non_numeric_sub_is_refused(keys: Keys) -> None:
    with pytest.raises(InvalidTokenError):
        verifier(keys).verify(token(keys, sub="admin"))


def test_broken_key_stops_the_start() -> None:
    with pytest.raises(JwtKeyError):
        load_public_key("not-base64!")
