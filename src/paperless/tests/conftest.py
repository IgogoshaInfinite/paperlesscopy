# файл 2/1
# 2/1
"""
Fixtures defined here are available to every test module under
src/paperless/tests/ (including sub-packages such as parsers/).

Session-scoped fixtures for the shared samples directory live here so
sub-package conftest files can reference them without duplicating path logic.
Parser-specific fixtures (concrete parser instances, format-specific sample
files) live in paperless/tests/parsers/conftest.py.
"""

# аннотации типов не вычисляются при загрузке модуля
from __future__ import annotations

# импорты ниже только для проверки типов
from typing import TYPE_CHECKING

# фикстуры
import pytest

# сброс синглтона реестра (paperless/parsers/registry.py)
from paperless.parsers.registry import reset_parser_registry

if TYPE_CHECKING:
    # тип фикстуры-генератора
    from collections.abc import Generator


@pytest.fixture(autouse=True)
def clean_registry() -> Generator[None, None, None]:
    """Reset the parser registry before and after every test.

    This prevents registry state from leaking between tests that call
    get_parser_registry() or init_builtin_parsers().
    """
    reset_parser_registry()
    yield
    reset_parser_registry()
# 2/1
