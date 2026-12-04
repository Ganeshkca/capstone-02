import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parents[1] / ".env")

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
if len(JWT_SECRET_KEY) < 32 or JWT_SECRET_KEY == "replace-with-a-secure-random-secret":
	raise RuntimeError("JWT_SECRET_KEY must be configured with a strong secret of at least 32 characters")

JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_MINUTES = 30

_origins = os.getenv("CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173")
CORS_ORIGINS = [origin.strip() for origin in _origins.split(",") if origin.strip()]
if not CORS_ORIGINS:
	raise RuntimeError("CORS_ORIGINS must contain at least one explicit frontend origin")
for origin in CORS_ORIGINS:
	parsed = urlsplit(origin)
	if (
		parsed.scheme not in {"http", "https"}
		or not parsed.hostname
		or parsed.username is not None
		or parsed.password is not None
		or parsed.path
		or parsed.query
		or parsed.fragment
		or "*" in origin
	):
		raise RuntimeError("CORS_ORIGINS must contain explicit HTTP(S) origins without paths")