# файл 3.2/1
# 3.2/1
# ожидаемая дата в test_parse
import datetime
# часовой пояс ожидаемой даты
import zoneinfo
# код 500 в test_convert_failure
from http import HTTPStatus
# пути к образцам
from pathlib import Path

# тесты, параметризация, raises
import pytest
# код 200 в test_request_pdf_a_format
from httpx import codes
# тип фикстуры settings (pytest-django)
from pytest_django.fixtures import Settings
# подмена ответов Tika и Gotenberg (pytest-httpx)
from pytest_httpx import HTTPXMock

# ожидаемая ошибка (documents/parsers.py)
from documents.parsers import ParseError
# аргумент configure (paperless/parsers/__init__.py)
from paperless.parsers import ParserContext
# проверка контракта (paperless/parsers/__init__.py)
from paperless.parsers import ParserProtocol
# проверяемый парсер (paperless/parsers/tika.py)
from paperless.parsers.tika import TikaDocumentParser


class TestTikaParserRegistryInterface:
    """Verify that TikaDocumentParser satisfies the ParserProtocol contract."""

    # Экземпляр удовлетворяет ParserProtocol
    def test_satisfies_parser_protocol(self) -> None:
        assert isinstance(TikaDocumentParser(), ParserProtocol)

    # Таблица MIME-типов - непустой словарь, вызывается на классе
    def test_supported_mime_types_is_classmethod(self) -> None:
        mime_types = TikaDocumentParser.supported_mime_types()
        assert isinstance(mime_types, dict)
        assert len(mime_types) > 0

    # TIKA_ENABLED=False - парсер не участвует
    def test_score_returns_none_when_tika_disabled(
        self,
        settings: Settings,
    ) -> None:
        settings.TIKA_ENABLED = False
        result = TikaDocumentParser.score(
            "application/vnd.oasis.opendocument.text",
            "sample.odt",
        )
        assert result is None

    # TIKA_ENABLED=True и ODT - есть оценка
    def test_score_returns_int_when_tika_enabled(
        self,
        settings: Settings,
    ) -> None:
        settings.TIKA_ENABLED = True
        result = TikaDocumentParser.score(
            "application/vnd.oasis.opendocument.text",
            "sample.odt",
        )
        assert isinstance(result, int)

    # PDF не офисный формат - оценки нет
    def test_score_returns_none_for_unsupported_mime(
        self,
        settings: Settings,
    ) -> None:
        settings.TIKA_ENABLED = True
        result = TikaDocumentParser.score("application/pdf", "doc.pdf")
        assert result is None

    # Архив OCR не делает
    def test_can_produce_archive_is_false(self) -> None:
        assert TikaDocumentParser().can_produce_archive is False

    # PDF для показа нужен всегда
    def test_requires_pdf_rendition_is_true(self) -> None:
        assert TikaDocumentParser().requires_pdf_rendition is True

    # До parse PDF нет - страниц None
    def test_get_page_count_returns_none_without_archive(
        self,
        tika_parser: TikaDocumentParser,
        sample_odt_file: Path,
    ) -> None:
        assert (
            tika_parser.get_page_count(
                sample_odt_file,
                "application/vnd.oasis.opendocument.text",
            )
            is None
        )

    # С PDF - число страниц
    def test_get_page_count_returns_int_with_pdf_archive(
        self,
        tika_parser: TikaDocumentParser,
        simple_digital_pdf_file: Path,
    ) -> None:
        tika_parser._archive_path = simple_digital_pdf_file
        count = tika_parser.get_page_count(simple_digital_pdf_file, "application/pdf")
        assert isinstance(count, int)
        assert count > 0


# Разбор, метаданные и конвертация с подменой ответов серверов
@pytest.mark.django_db()
class TestTikaParser:
    # Текст и дата из ответа Tika, PDF из ответа Gotenberg
    def test_parse(
        self,
        httpx_mock: HTTPXMock,
        settings: Settings,
        tika_parser: TikaDocumentParser,
        sample_odt_file: Path,
    ) -> None:
        settings.TIME_ZONE = "America/Chicago"
        # Pretend parse response
        httpx_mock.add_response(
            json={
                "Content-Type": "application/vnd.oasis.opendocument.text",
                "X-TIKA:Parsed-By": [],
                "X-TIKA:content": "the content",
                "dcterms:created": "2020-11-21T00:00:00",
            },
        )
        # Pretend convert to PDF response
        httpx_mock.add_response(content=b"PDF document")

        tika_parser.configure(ParserContext())
        tika_parser.parse(sample_odt_file, "application/vnd.oasis.opendocument.text")

        assert tika_parser.get_text() == "the content"
        assert tika_parser.get_archive_path() is not None
        with Path(tika_parser.get_archive_path()).open("rb") as f:
            assert f.read() == b"PDF document"

        assert tika_parser.get_date() == datetime.datetime(
            2020,
            11,
            21,
            tzinfo=zoneinfo.ZoneInfo("America/Chicago"),
        )

    # Метаданные из ответа Tika
    def test_metadata(
        self,
        httpx_mock: HTTPXMock,
        tika_parser: TikaDocumentParser,
        sample_odt_file: Path,
    ) -> None:
        httpx_mock.add_response(
            json={
                "Content-Type": "application/vnd.oasis.opendocument.text",
                "X-TIKA:Parsed-By": [],
                "Some-key": "value",
                "dcterms:created": "2020-11-21T00:00:00",
            },
        )

        metadata = tika_parser.extract_metadata(
            sample_odt_file,
            "application/vnd.oasis.opendocument.text",
        )

        assert "dcterms:created" in [m["key"] for m in metadata]
        assert "Some-key" in [m["key"] for m in metadata]

    def test_convert_failure(
        self,
        httpx_mock: HTTPXMock,
        tika_parser: TikaDocumentParser,
        sample_odt_file: Path,
    ) -> None:
        """
        GIVEN:
            - Document needs to be converted to PDF
        WHEN:
            - Gotenberg server returns an error
        THEN:
            - Parse error is raised
        """
        # Pretend convert to PDF response
        httpx_mock.add_response(status_code=HTTPStatus.INTERNAL_SERVER_ERROR)

        with pytest.raises(ParseError):
            tika_parser._convert_to_pdf(sample_odt_file)

    @pytest.mark.parametrize(
        ("setting_value", "expected_form_value"),
        [
            ("pdfa", "PDF/A-2b"),
            ("pdfa-1", "PDF/A-2b"),
            ("pdfa-2", "PDF/A-2b"),
            ("pdfa-3", "PDF/A-3b"),
        ],
    )
    def test_request_pdf_a_format(
        self,
        setting_value: str,
        expected_form_value: str,
        httpx_mock: HTTPXMock,
        settings: Settings,
        sample_odt_file: Path,
    ) -> None:
        """
        GIVEN:
            - Document needs to be converted to PDF
        WHEN:
            - Specific PDF/A format requested
        THEN:
            - Request to Gotenberg contains the expected PDF/A format string
        """
        # Parser must be created after the setting is changed so that
        # OutputTypeConfig reads the correct value at __init__ time.
        settings.OCR_OUTPUT_TYPE = setting_value
        httpx_mock.add_response(
            status_code=codes.OK,
            content=b"PDF document",
            method="POST",
        )

        with TikaDocumentParser() as parser:
            parser._convert_to_pdf(sample_odt_file)

        request = httpx_mock.get_request()

        assert request is not None

        expected_field_name = "pdfa"

        content_type = request.headers["Content-Type"]
        assert "multipart/form-data" in content_type

        boundary = content_type.split("boundary=")[1]

        parts = request.content.split(f"--{boundary}".encode())

        form_field_found = any(
            f'name="{expected_field_name}"'.encode() in part
            and expected_form_value.encode() in part
            for part in parts
        )

        assert form_field_found

        # Field updates must be disabled so LibreOffice preserves document
        # fields (e.g. auto-date fields) as authored rather than refreshing
        # them to the current date.
        assert any(
            b'name="updateIndexes"' in part and b"false" in part for part in parts
        )

        httpx_mock.reset()
# 3.2/1
