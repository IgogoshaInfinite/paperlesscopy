# файл 1/2
# 1/5
# Celery-приложение; импорт здесь создает его при старте Django (paperless/celery.py)
from paperless.celery import app as celery_app
# импорт регистрирует системные проверки (paperless/checks.py)  # 1/6
from paperless.checks import paths_check  # 1/6
from paperless.checks import settings_values_check  # 1/6

__all__ = [
    "celery_app",
    "paths_check",  # 1/6
    "settings_values_check",  # 1/6
]
# 1/5
