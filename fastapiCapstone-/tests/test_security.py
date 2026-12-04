import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.config import JWT_ALGORITHM, JWT_EXPIRATION_MINUTES, JWT_SECRET_KEY
from app.security import create_access_token, decode_access_token, hash_password, verify_password


def test_argon2_password_hash_and_verification() -> None:
	hashed = hash_password("test-password")
	assert hashed.startswith("$argon2")
	assert hashed != "test-password"
	assert verify_password("test-password", hashed)
	assert not verify_password("wrong-password", hashed)


@pytest.mark.parametrize("hashed", ["not-a-hash", "$argon2id$broken"])
def test_malformed_hash_is_rejected(hashed) -> None:
	assert not verify_password("test-password", hashed)


def test_access_token_has_required_claims_and_lifetime() -> None:
	claims = decode_access_token(create_access_token("42", "a" * 64))
	assert claims["sub"] == "42"
	assert claims["exp"] - claims["iat"] == JWT_EXPIRATION_MINUTES * 60


@pytest.mark.parametrize("claim", ["sub", "iat", "exp", "ver"])
def test_missing_required_claim_is_rejected(claim) -> None:
	now = datetime.now(timezone.utc)
	claims = {"sub": "42", "iat": now, "exp": now + timedelta(minutes=30), "ver": "a" * 64}
	claims.pop(claim)
	token = jwt.encode(claims, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
	with pytest.raises(jwt.InvalidTokenError):
		decode_access_token(token)


def test_expired_and_tampered_tokens_are_rejected() -> None:
	now = datetime.now(timezone.utc)
	expired = jwt.encode(
		{"sub": "42", "iat": now - timedelta(minutes=2), "exp": now - timedelta(minutes=1), "ver": "a" * 64},
		JWT_SECRET_KEY,
		algorithm=JWT_ALGORITHM,
	)
	with pytest.raises(jwt.InvalidTokenError):
		decode_access_token(expired)
	wrong_signature = jwt.encode(
		{"sub": "42", "iat": now, "exp": now + timedelta(minutes=30), "ver": "a" * 64},
		"different-test-signing-key-with-at-least-32-characters",
		algorithm=JWT_ALGORITHM,
	)
	with pytest.raises(jwt.InvalidTokenError):
		decode_access_token(wrong_signature)


def test_unexpected_jwt_algorithm_is_rejected() -> None:
	now = datetime.now(timezone.utc)
	token = jwt.encode(
		{"sub": "42", "iat": now, "exp": now + timedelta(minutes=30), "ver": "a" * 64},
		JWT_SECRET_KEY,
		algorithm="HS512",
	)
	with pytest.raises(jwt.InvalidTokenError):
		decode_access_token(token)


@pytest.mark.parametrize("secret", ["", "short", "replace-with-a-secure-random-secret"])
def test_missing_or_placeholder_secret_fails_closed(secret) -> None:
	environment = {**os.environ, "JWT_SECRET_KEY": secret}
	result = subprocess.run(
		[sys.executable, "-c", "import app.config"],
		env=environment,
		capture_output=True,
		text=True,
		check=False,
	)
	assert result.returncode != 0
	assert "JWT_SECRET_KEY must be configured" in result.stderr


def test_wildcard_cors_origin_is_rejected() -> None:
	environment = {**os.environ, "CORS_ORIGINS": "*"}
	result = subprocess.run(
		[sys.executable, "-c", "import app.config"],
		env=environment,
		capture_output=True,
		text=True,
		check=False,
	)
	assert result.returncode != 0
	assert "CORS_ORIGINS" in result.stderr