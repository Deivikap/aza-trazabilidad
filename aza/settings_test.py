from .settings import *  # noqa
import os
# Por defecto SQLite en memoria (rápido). Con DB_ENGINE=mysql o postgres se prueba contra el motor real
# (usa la base de pruebas test_<DB_NAME>, que Django crea y destruye).
if os.environ.get("DB_ENGINE", "sqlite") not in ("mysql", "postgres"):
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
MONGO_URI = "mongomock"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
AXES_ENABLED = True
LOGIN_CAPTCHA_ENABLED = False  # En tests heredados se desactiva; los tests de CAPTCHA lo activan con override_settings
DEBUG = False
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}  # sin acceso a BD en la limpieza entre pruebas
