# шаг 1/2
# неизменяемая константа
from typing import Final

# Версия; выводится в лог в paperless/wsgi.py
__version__: Final[tuple[int, int, int]] = (3, 4, 1)
# Version string like X.Y.Z
__full_version_str__: Final[str] = ".".join(map(str, __version__))
# Version string like X.Y
__major_minor_version_str__: Final[str] = ".".join(map(str, __version__[:-1]))
# конец шага 1/2
