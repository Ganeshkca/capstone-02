import logging

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user, unauthorized
from app.database import get_database_session
from app.db.models import UserRow
from app.schemas import LoginRequest, TokenResponse, UserResponse
from app.security import DUMMY_PASSWORD_HASH, create_access_token, user_token_version, verify_password


router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger(__name__)


@router.post("/login", response_model=TokenResponse)
def login(
	request: LoginRequest,
	session: Session = Depends(get_database_session),
) -> TokenResponse:
	user = session.scalar(select(UserRow).where(UserRow.username == request.username))
	hashed_password = user.hashed_password if user is not None else DUMMY_PASSWORD_HASH
	valid_password = verify_password(request.password.get_secret_value(), hashed_password)
	if user is None or not user.is_active or not valid_password:
		logger.info("Authentication failed")
		raise unauthorized()
	logger.info("Authentication succeeded")
	return TokenResponse(access_token=create_access_token(str(user.id), user_token_version(user)))


@router.get("/me", response_model=UserResponse)
def read_current_user(user: UserRow = Depends(get_current_user)) -> UserResponse:
	return UserResponse.model_validate(user)