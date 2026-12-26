import os
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
DEBUG = False
ALLOWED_HOSTS = ["*"]  # demo only
INSTALLED_APPS = ["django.contrib.auth", "django.contrib.contenttypes", "core"]
MIDDLEWARE = []
ROOT_URLCONF = "core.views"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": os.environ.get("DB_NAME", "edfs"), "USER": os.environ.get("DB_USER", "edfs"),
    "PASSWORD": os.environ.get("DB_PASSWORD", "edfs"), "HOST": os.environ.get("DB_HOST", "localhost"),
}}
MEDIA_ROOT = os.environ.get("MEDIA_ROOT", "files")
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
