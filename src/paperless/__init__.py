# шаг 1/5
# Celery-приложение; импорт здесь создает его при старте Django (paperless/celery.py)
from paperless.celery import app as celery_app

__all__ = [
    "celery_app",
]
# конец шага 1/5
