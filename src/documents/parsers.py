# файл 2/3
# 2/3
# аннотации типов не вычисляются при загрузке модуля
from __future__ import annotations

# расширение по MIME-типу, если парсер его не знает
import mimetypes

# реестр парсеров (paperless/parsers/registry.py)
from paperless.parsers.registry import get_parser_registry


def get_default_file_extension(mime_type: str) -> str:
    """
    Returns the default file extension for a mimetype, or
    an empty string if it could not be determined
    """
    parser_class = get_parser_registry().get_parser_for_file(mime_type, "")
    if parser_class is not None:
        supported = parser_class.supported_mime_types()
        if mime_type in supported:
            return supported[mime_type]

    ext = mimetypes.guess_extension(mime_type)
    return ext if ext else ""
# 2/3


# 2/6
# Все расширения типов, которые умеют парсеры; фильтр команды document_consumer
def get_supported_file_extensions() -> set[str]:
    extensions = set()
    for parser_class in get_parser_registry().all_parsers():
        for mime_type, ext in parser_class.supported_mime_types().items():
            extensions.update(mimetypes.guess_all_extensions(mime_type))
            # Python's stdlib might be behind, so also add what the parser
            # says is the default extension
            # This makes image/webp supported on Python < 3.11
            extensions.add(ext)

    return extensions
# 2/6


# 2/3
# Ошибка разбора; парсеры бросают ее из parse(), consumer ловит (documents/consumer.py)
class ParseError(Exception):
    pass
# 2/3
