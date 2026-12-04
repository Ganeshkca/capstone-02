from collections.abc import Mapping
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.db.models import UserRow
from app.security import hash_password


ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
DEMO_USERS = (
	("admin", "admin", "DEMO_ADMIN_PASSWORD", "replace-with-a-private-admin-password"),
	("viewer", "viewer", "DEMO_VIEWER_PASSWORD", "replace-with-a-private-viewer-password"),
)
MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128


def load_demo_passwords(path: Path = ENV_PATH) -> dict[str, str]:
	if not path.is_file():
		raise ValueError("Set the demo password variables in the local .env file.")
	values = dotenv_values(path, interpolate=False)
	passwords = {}
	for username, _, variable, placeholder in DEMO_USERS:
		password = values.get(variable)
		if (
			password is None
			or not password.strip()
			or password == placeholder
			or not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH
		):
			raise ValueError(
				f"Set {variable} in the local .env file to a private password "
				f"of {MIN_PASSWORD_LENGTH}-{MAX_PASSWORD_LENGTH} characters."
			)
		passwords[username] = password
	return passwords


def seed_users(session: Session, passwords: Mapping[str, str]) -> tuple[list[str], list[str]]:
	for username, _, variable, placeholder in DEMO_USERS:
		password = passwords.get(username)
		if (
			password is None
			or not password.strip()
			or password == placeholder
			or not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH
		):
			raise ValueError(f"Invalid local password for {variable}.")

	usernames = [username for username, _, _, _ in DEMO_USERS]
	existing = set(session.scalars(select(UserRow.username).where(UserRow.username.in_(usernames))).all())
	created = []
	skipped = []
	for username, role, _, _ in DEMO_USERS:
		if username in existing:
			skipped.append(username)
			continue
		session.add(UserRow(
			username=username,
			hashed_password=hash_password(passwords[username]),
			role=role,
			is_active=True,
		))
		created.append(username)
	session.commit()
	return created, skipped


def main() -> None:
	try:
		passwords = load_demo_passwords()
	except ValueError as error:
		raise SystemExit(str(error)) from None

	try:
		with SessionLocal() as session:
			created, skipped = seed_users(session, passwords)
	except Exception:
		raise SystemExit("Unable to seed demo users; the transaction was not completed.") from None

	print(f"Created: {', '.join(created) if created else 'none'}")
	print(f"Skipped existing: {', '.join(skipped) if skipped else 'none'}")


if __name__ == "__main__":
	main()