# файл 1/7
# 1/7
"""Fixtures available to every Paperless-ngx app.

Loaded automatically for every test path. Keep module-scope imports minimal:
this file is imported for every session,  so anything heavy belongs inside
the fixture body that needs it.
"""

# аннотации типов не вычисляются при загрузке модуля
from __future__ import annotations

# импорты ниже только для проверки типов
from typing import TYPE_CHECKING

# фикстуры
import pytest

if TYPE_CHECKING:
    # тип фикстуры-генератора
    from collections.abc import Generator
    # тип tmp_path
    from pathlib import Path

    # тип фикстуры settings (pytest-django)
    from pytest_django.fixtures import Settings

    # набор временных папок (paperless_testing/dirs.py)
    from paperless_testing.dirs import PaperlessDirs


@pytest.fixture
def paperless_dirs(
    tmp_path: Path,
    settings: Settings,
) -> Generator[PaperlessDirs, None, None]:
    """The standard temp directory layout, applied to Django settings."""
    # раскладка папок и ее перенос в настройки (paperless_testing/dirs.py)
    from paperless_testing.dirs import build_paperless_dirs
    from paperless_testing.dirs import dirs_settings

    dirs = build_paperless_dirs(tmp_path)
    for name, value in dirs_settings(dirs).items():
        setattr(settings, name, value)

    yield dirs
# 1/7
