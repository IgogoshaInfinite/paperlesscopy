# Celery-приложение; импорт здесь создает его при старте Django (paperless/celery.py)
from paperless.celery import app as celery_app

__all__ = [
    "celery_app",
]
