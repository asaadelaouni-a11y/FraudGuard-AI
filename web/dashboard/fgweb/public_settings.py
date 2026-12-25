from .settings import *
import os

DEBUG = False

PUBLIC_HOST = os.environ["FRAUDGUARD_PUBLIC_HOST"]

SECRET_KEY = os.environ["DJANGO_PUBLIC_SECRET_KEY"]

ALLOWED_HOSTS = [
    PUBLIC_HOST,
    "127.0.0.1",
    "localhost"
]

CSRF_TRUSTED_ORIGINS = [
    "https://" + PUBLIC_HOST
]

SECURE_PROXY_SSL_HEADER = (
    "HTTP_X_FORWARDED_PROTO",
    "https"
)

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True

SECURE_CONTENT_TYPE_NOSNIFF = True

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": "/public-state/db.sqlite3"
    }
}
