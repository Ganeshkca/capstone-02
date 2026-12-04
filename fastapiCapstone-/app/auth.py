import hmac

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_database_session
from app.db.models import UserRow
from app.security import decode_access_token, user_token_version


bearer = HTTPBearer(auto_error=False)


def unauthorized() -> HTTPException:
	return HTTPException(
		status_code=status.HTTP_401_UNAUTHORIZED,
		detail="Invalid credentials",
		headers={"WWW-Authenticate": "Bearer"},
	)


def get_current_user(
	credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
	session: Session = Depends(get_database_session),
) -> UserRow:
	if credentials is None:
		raise unauthorized()
	try:
		claims = decode_access_token(credentials.credentials)
		subject = claims["sub"]
		if not subject.isascii() or not subject.isdigit() or len(subject) > 19:
			raise ValueError("Invalid subject")
		user_id = int(subject)
		if user_id < 1 or user_id > 9223372036854775807:
			raise ValueError("Invalid subject")
	except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
		raise unauthorized() from None
	user = session.scalar(select(UserRow).where(UserRow.id == user_id))
	if user is None or not user.is_active or not hmac.compare_digest(claims["ver"], user_token_version(user)):
		raise unauthorized()
	return user


def require_admin(user: UserRow = Depends(get_current_user)) -> UserRow:
	if user.role != "admin":
		raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
	return user