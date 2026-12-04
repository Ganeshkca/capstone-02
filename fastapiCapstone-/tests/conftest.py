import os
import secrets


os.environ["JWT_SECRET_KEY"] = secrets.token_urlsafe(48)
os.environ["NETPULSE_DATABASE_URL"] = "sqlite://"