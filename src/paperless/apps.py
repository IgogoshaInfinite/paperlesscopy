# шаг 1/2
# базовый класс приложения Django
from django.apps import AppConfig
# перевод строк
from django.utils.translation import gettext_lazy as _


# Приложение paperless; подключено в INSTALLED_APPS (settings/__init__.py)
class PaperlessConfig(AppConfig):
    name = "paperless"

    verbose_name = _("Paperless")
# конец шага 1/2
