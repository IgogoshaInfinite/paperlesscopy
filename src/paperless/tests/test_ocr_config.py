# файл 3.1/3
# 3.1/3
"""Tests for OcrConfig archive_file_generation field behavior."""

# аннотации типов не вычисляются при загрузке модуля
from __future__ import annotations

# импорты ниже только для проверки типов
from typing import TYPE_CHECKING

# фикстуры
import pytest
# значения окружения для OcrConfig
from django.test import override_settings

# тестируемый класс (paperless/config.py)
from paperless.config import OcrConfig

if TYPE_CHECKING:
    # тип фикстуры null_app_config
    from unittest.mock import MagicMock


@pytest.fixture()
def null_app_config(mocker) -> MagicMock:
    """Mock ApplicationConfiguration with all fields None → falls back to Django settings."""
    return mocker.MagicMock(
        output_type=None,
        pages=None,
        language=None,
        mode=None,
        archive_file_generation=None,
        image_dpi=None,
        unpaper_clean=None,
        deskew=None,
        rotate_pages=None,
        rotate_pages_threshold=None,
        max_image_pixels=None,
        color_conversion_strategy=None,
        user_args=None,
    )


# Фабрика OcrConfig с подменённой записью настроек
@pytest.fixture()
def make_ocr_config(mocker, null_app_config):
    mocker.patch(
        "paperless.config.BaseConfig._get_config_instance",
        return_value=null_app_config,
    )

    def _make(**django_settings_overrides):
        with override_settings(**django_settings_overrides):
            return OcrConfig()

    return _make


# Откуда берётся archive_file_generation
class TestOcrConfigArchiveFileGeneration:
    # auto из окружения
    def test_auto_from_settings(self, make_ocr_config) -> None:
        cfg = make_ocr_config(OCR_MODE="auto", ARCHIVE_FILE_GENERATION="auto")
        assert cfg.archive_file_generation == "auto"

    # always из окружения
    def test_always_from_settings(self, make_ocr_config) -> None:
        cfg = make_ocr_config(ARCHIVE_FILE_GENERATION="always")
        assert cfg.archive_file_generation == "always"

    # never из окружения
    def test_never_from_settings(self, make_ocr_config) -> None:
        cfg = make_ocr_config(ARCHIVE_FILE_GENERATION="never")
        assert cfg.archive_file_generation == "never"

    # Значение из базы важнее окружения
    def test_db_value_overrides_setting(self, make_ocr_config, null_app_config) -> None:
        null_app_config.archive_file_generation = "never"
        cfg = make_ocr_config(ARCHIVE_FILE_GENERATION="always")
        assert cfg.archive_file_generation == "never"
# 3.1/3
