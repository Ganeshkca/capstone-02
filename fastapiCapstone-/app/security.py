import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import HashVerificationError, UnknownHashError

from app.config import JWT_ALGORITHM, JWT_EXPIRATION_MINUTES, JWT_SECRET_KEY
from app.db.models import UserRow


_password_hash = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = _password_hash.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
	return _password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
	try:
		return _password_hash.verify(password, hashed_password)
	except (HashVerificationError, UnknownHashError, TypeError, ValueError):
		return False


def user_token_version(user: UserRow) -> str:
	account_data = json.dumps(
		[user.id, user.username, user.created_at.isoformat(), user.hashed_password],
		separators=(",", ":"),
	).encode("utf-8")
	return hmac.new(JWT_SECRET_KEY.encode("utf-8"), account_data, hashlib.sha256).hexdigest()


def create_access_token(subject: str, account_version: str) -> str:
	issued_at = datetime.now(timezone.utc)
	return jwt.encode(
		{
			"sub": subject,
			"ver": account_version,
			"iat": issued_at,
			"exp": issued_at + timedelta(minutes=JWT_EXPIRATION_MINUTES),
		},
		JWT_SECRET_KEY,
		algorithm=JWT_ALGORITHM,
	)


def decode_access_token(token: str) -> dict:
	claims = jwt.decode(
		token,
		JWT_SECRET_KEY,
		algorithms=[JWT_ALGORITHM],
		options={"require": ["sub", "iat", "exp", "ver"]},
	)
	if (
		not isinstance(claims["sub"], str)
		or not claims["sub"]
		or not isinstance(claims["ver"], str)
		or len(claims["ver"]) != 64
		or any(character not in "0123456789abcdef" for character in claims["ver"])
		or type(claims["iat"]) is not int
		or type(claims["exp"]) is not int
	):
		raise jwt.InvalidTokenError("Invalid token claims")
	return claims