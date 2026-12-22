# файл 2/6
# 2/6
# тесты парсеров
import pytest

# расширение по MIME-типу (documents/parsers.py)
from documents.parsers import get_default_file_extension
# поддерживаемые расширения (documents/parsers.py)
from documents.parsers import get_supported_file_extensions
# реестр парсеров (paperless/parsers/registry.py)
from paperless.parsers.registry import get_parser_registry
# ожидаемый парсер (paperless/parsers/text.py)
from paperless.parsers.text import TextDocumentParser


# Какой парсер и расширение выбираются по MIME-типу
@pytest.mark.django_db
class TestParserAvailability:
    @pytest.mark.parametrize(
        ("mime_type", "ext"),
        [
            pytest.param("text/plain", ".txt", id="plain"),
            pytest.param("text/csv", ".csv", id="csv"),
        ],
    )
    def test_text_parser(self, mime_type: str, ext: str) -> None:
        """
        GIVEN:
            - Various mime types of a text form
        WHEN:
            - The parser class is instantiated
        THEN:
            - The text based parser is returned
        """
        assert ext in get_supported_file_extensions()
        assert get_default_file_extension(mime_type) == ext
        assert isinstance(
            get_parser_registry().get_parser_for_file(mime_type, "")(),
            TextDocumentParser,
        )

    # Неизвестный тип - парсера нет
    def test_no_parser_for_mime(self) -> None:
        assert get_parser_registry().get_parser_for_file("text/sdgsdf", "") is None

    # Без парсера расширение из mimetypes, для мусора - пустое
    def test_default_extension(self) -> None:
        # Test no parser declared still returns an extension
        assert get_default_file_extension("application/zip") == ".zip"

        # Test invalid mimetype returns no extension
        assert get_default_file_extension("aasdasd/dgfgf") == ""
# 2/6
