# файл 2/2
# 2/2
# результат проверки
from django.core.checks import Error
# регистрация системной проверки Django
from django.core.checks import register

# реестр парсеров (paperless/parsers/registry.py)
from paperless.parsers.registry import get_parser_registry


# Ошибка, если в реестре нет ни одного парсера
@register()
def parser_check(app_configs, **kwargs):
    if not get_parser_registry().all_parsers():
        return [
            Error(
                "No parsers found. This is a bug. The consumer won't be "
                "able to consume any documents without parsers.",
            ),
        ]
    return []
# 2/2
