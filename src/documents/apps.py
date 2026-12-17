# файл 1/8
# 1/8
# базовый класс приложения Django
from django.apps import AppConfig
# перевод строк
from django.utils.translation import gettext_lazy as _


# Приложение documents; подключено в INSTALLED_APPS (settings/__init__.py)
class DocumentsConfig(AppConfig):
    name = "documents"

    verbose_name = _("Documents")
# 1/8
