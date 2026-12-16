import os

from .settings import *


DEBUG = False

SECRET_KEY = os.environ['DJANGO_SECRET_KEY']

HOST = os.environ['DJANGO_HOST'].strip()

ALLOWED_HOSTS = [HOST]

CSRF_TRUSTED_ORIGINS = [
    f'https://{HOST}',
]

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

SECURE_CONTENT_TYPE_NOSNIFF = True

SECURE_HSTS_SECONDS = 3600

# Перенаправление HTTP на HTTPS
# будет настроено на стороне PythonAnywhere.
SECURE_SSL_REDIRECT = False