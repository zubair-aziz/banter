"""Local (non-Docker) settings overlay.

Used ONLY when the Docker stack cannot run (see docs/build-notes/verify.md).
Keeps config.settings as the canonical Docker configuration; swaps the
infrastructure pieces (Postgres, Redis, Celery broker) for local equivalents:
SQLite, the in-memory channel layer, local-memory cache and eager Celery.
Run with: DJANGO_SETTINGS_MODULE=config.settings_local (or pytest --ds=...).
"""

import os

from .settings import *  # noqa: F401,F403
from .settings import BASE_DIR

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get(
            "LOCAL_SQLITE_PATH", str(BASE_DIR / "local.sqlite3")
        ),
    }
}

# In-process fakeredis for presence tracking (realtime/presence.py).
REDIS_URL = "memory://"

CHANNEL_LAYERS = {
    "default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}
}

CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
}

# Run Celery tasks inline (no broker available locally).
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
