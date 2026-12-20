# файл 2/3
# 2/3
"""Filesystem assertions for unittest-style tests."""

# аннотации типов не вычисляются при загрузке модуля
from __future__ import annotations

# проверка файла по пути
from pathlib import Path
# импорты ниже только для проверки типов
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # тип пути в аргументах
    from os import PathLike


# Проверки файлов для TestCase-тестов
class FileSystemAssertsMixin:
    def assertIsFile(self, path: PathLike[str] | str) -> None:
        if not Path(path).resolve().is_file():
            raise AssertionError(f"File does not exist: {path}")

    def assertIsNotFile(self, path: PathLike[str] | str) -> None:
        if Path(path).resolve().is_file():
            raise AssertionError(f"File does exist: {path}")
# 2/3
