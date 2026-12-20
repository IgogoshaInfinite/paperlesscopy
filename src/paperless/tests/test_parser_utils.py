# файл 2/2
# 2/2
"""Tests for paperless.parsers.utils helpers."""

# аннотации типов не вычисляются при загрузке модуля
from __future__ import annotations

# BOM для тестовых файлов
import codecs
# тип tmp_path
from pathlib import Path

# проверяемая функция (paperless/parsers/utils.py)
from paperless.parsers.utils import read_file_handle_unicode_errors


# Чтение текста: BOM, NUL-байты, битый UTF-8
class TestReadFileHandleUnicodeErrors:
    # Обычный UTF-8
    def test_plain_utf8(self, tmp_path: Path) -> None:
        f = tmp_path / "plain.txt"
        f.write_bytes(b"hello world")
        assert read_file_handle_unicode_errors(f) == "hello world"

    # UTF-8 с BOM - BOM отбрасывается
    def test_utf8_bom(self, tmp_path: Path) -> None:
        f = tmp_path / "bom.txt"
        f.write_bytes(codecs.BOM_UTF8 + b"hello")
        assert read_file_handle_unicode_errors(f) == "hello"

    # UTF-16 LE по BOM
    def test_utf16_le(self, tmp_path: Path) -> None:
        f = tmp_path / "utf16le.txt"
        f.write_bytes(codecs.BOM_UTF16_LE + "hello".encode("utf-16-le"))
        assert read_file_handle_unicode_errors(f) == "hello"

    # UTF-16 BE по BOM
    def test_utf16_be(self, tmp_path: Path) -> None:
        f = tmp_path / "utf16be.txt"
        f.write_bytes(codecs.BOM_UTF16_BE + "hello".encode("utf-16-be"))
        assert read_file_handle_unicode_errors(f) == "hello"

    # NUL-байты удаляются
    def test_nul_bytes_stripped(self, tmp_path: Path) -> None:
        f = tmp_path / "null-bytes.txt"
        f.write_bytes(b"foo\x00bar")
        assert read_file_handle_unicode_errors(f) == "foobar"

    # Битые байты заменяются, чтение не падает
    def test_invalid_utf8_replaced(self, tmp_path: Path) -> None:
        f = tmp_path / "bad.txt"
        f.write_bytes(b"ok\x80\x81bad")
        result = read_file_handle_unicode_errors(f)
        assert "ok" in result
        assert "bad" in result
        assert "\x00" not in result
# 2/2
