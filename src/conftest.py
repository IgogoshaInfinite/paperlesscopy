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

# пути к общим образцам (paperless_testing/samples.py)
from paperless_testing import samples  # 3.1/2

if TYPE_CHECKING:
    # тип фикстуры-генератора
    from collections.abc import Generator
    # тип tmp_path
    from pathlib import Path

    # тип фикстуры settings (pytest-django)
    from pytest_django.fixtures import Settings

    # набор временных папок (paperless_testing/dirs.py)
    from paperless_testing.dirs import PaperlessDirs

# 1/7


# 4/1
# Перед каждым тестом чистит кэши ContentType и guardian; права на объекты (этап 4/4)
@pytest.fixture(autouse=True)
def _clear_content_type_caches() -> None:
    """Clear Django's ContentType cache and guardian's lru_cache before each test.

    Tests that delete and reinsert ContentType/Permission rows (e.g. the
    importer) corrupt both caches. Without this fixture a subsequent test on
    the same xdist worker sees stale ContentType objects and guardian raises
    MixedContentTypeError.
    """
    # кэш типов содержимого Django
    from django.contrib.contenttypes.models import ContentType
    # lru_cache типов содержимого в guardian
    from guardian.shortcuts import clear_ct_cache

    ContentType.objects.clear_cache()
    clear_ct_cache()
# 4/1


# 1/7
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


# 3.1/2
@pytest.fixture(scope="session")
def simple_digital_pdf_file() -> Path:
    """One-page PDF with a text layer."""
    return samples.SIMPLE_DIGITAL_PDF
# 3.1/2


# 3.1/3
@pytest.fixture(scope="session")
def multi_page_digital_pdf_file() -> Path:
    """Three-page PDF with a text layer."""
    return samples.MULTI_PAGE_DIGITAL_PDF


@pytest.fixture(scope="session")
def with_form_pdf_file() -> Path:
    """PDF containing a fillable form."""
    return samples.WITH_FORM_PDF
# 3.1/3


# 3.1/2
@pytest.fixture(scope="session")
def multi_page_images_pdf_file() -> Path:
    """Multi-page PDF of scanned images, no text layer."""
    return samples.MULTI_PAGE_IMAGES_PDF
# 3.1/2
