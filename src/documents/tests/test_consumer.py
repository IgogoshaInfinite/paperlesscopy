# файл 2/3
# 2/3
# ожидаемые даты (TestConsumerCreatedDate)
import datetime  # 3.1/6
# копирование образцов
import shutil
# права на запуск тестовых скриптов (PreConsumeTestCase)
import stat  # 3.1/3
# временная папка фиктивного парсера
import tempfile
# пути к файлам
from pathlib import Path
# подмена magic и реестра
from unittest import mock

# SCRATCH_DIR для фиктивного парсера
from django.conf import settings
# тесты с базой данных
from django.test import TestCase
# CONSUMER_DELETE_DUPLICATES в тестах
from django.test import override_settings

# ошибка обработки (documents/consumer.py)
from documents.consumer import ConsumerError
# переопределения (documents/data_models.py)
from documents.data_models import DocumentMetadataOverrides
# модель документа (documents/models.py)
from documents.models import Document
# ошибка разбора для FaultyParser (documents/parsers.py)
from documents.parsers import ParseError
# статусы прогресса (documents/plugins/helpers.py)
from documents.plugins.helpers import ProgressStatusOptions
# get_consumer (documents/tests/utils.py)
from documents.tests.utils import GetConsumerMixin
# assertIsFile, assertIsNotFile (paperless_testing/assertions.py)
from paperless_testing.assertions import FileSystemAssertsMixin
# self.dirs с временными папками (paperless_testing/dirs.py)
from paperless_testing.dirs import DirectoriesMixin
# PDF-образец, который DummyParser кладет как архив (paperless_testing/samples.py)
from paperless_testing.samples import MULTI_PAGE_IMAGES_PDF
# основной PDF-образец (paperless_testing/samples.py)
from paperless_testing.samples import SIMPLE_DIGITAL_PDF


class _BaseNewStyleParser:
    """Minimal ParserProtocol implementation for use in consumer tests."""

    name: str = "test-parser"
    version: str = "0.1"
    author: str = "test"
    url: str = "test"

    @classmethod
    def supported_mime_types(cls) -> dict:
        return {
            "application/pdf": ".pdf",
            "image/png": ".png",
            "message/rfc822": ".eml",
        }

    @classmethod
    def score(cls, mime_type: str, filename: str, path=None):
        return 0 if mime_type in cls.supported_mime_types() else None

    @property
    def can_produce_archive(self) -> bool:
        return True

    @property
    def requires_pdf_rendition(self) -> bool:
        return False

    def __init__(self) -> None:
        self._tmpdir: Path | None = None
        self._text: str | None = None
        self._archive: Path | None = None
        self._thumb: Path | None = None

    def __enter__(self):
        self._tmpdir = Path(
            tempfile.mkdtemp(prefix="paperless-test-", dir=settings.SCRATCH_DIR),
        )
        _, thumb = tempfile.mkstemp(suffix=".webp", dir=self._tmpdir)
        self._thumb = Path(thumb)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._tmpdir and self._tmpdir.exists():
            shutil.rmtree(self._tmpdir, ignore_errors=True)

    def configure(self, context) -> None:
        """
        Test parser doesn't do anything with context
        """

    def parse(self, document_path, mime_type, *, produce_archive: bool = True) -> None:
        raise NotImplementedError

    def get_text(self) -> str | None:
        return self._text

    def get_date(self):
        return None

    def get_archive_path(self):
        return self._archive

    def get_thumbnail(self, document_path, mime_type) -> Path:
        return self._thumb

    def get_page_count(self, document_path, mime_type):
        return None

    def extract_metadata(self, document_path, mime_type) -> list:
        return []


# Текст "The Text" и архив из MULTI_PAGE_IMAGES_PDF
class DummyParser(_BaseNewStyleParser):
    _ARCHIVE_SRC = MULTI_PAGE_IMAGES_PDF

    def parse(self, document_path, mime_type, *, produce_archive: bool = True) -> None:
        self._text = "The Text"
        if produce_archive and self._tmpdir:
            self._archive = self._tmpdir / "archive.pdf"
            shutil.copy(self._ARCHIVE_SRC, self._archive)


# parse() бросает ParseError
class FaultyParser(_BaseNewStyleParser):
    def parse(self, document_path, mime_type, *, produce_archive: bool = True) -> None:
        raise ParseError("Does not compute.")


# parse() бросает обычное исключение
class FaultyGenericExceptionParser(_BaseNewStyleParser):
    def parse(self, document_path, mime_type, *, produce_archive: bool = True) -> None:
        raise Exception("Generic exception.")


# Замена magic.from_file: MIME-тип по имени и расширению файла
def fake_magic_from_file(file, *, mime=False):  # NOSONAR
    if mime:
        filepath = Path(file)
        if filepath.name.startswith("invalid_pdf"):
            return "application/octet-stream"
        if filepath.name.startswith("valid_pdf"):
            return "application/pdf"
        if filepath.suffix == ".pdf":
            return "application/pdf"
        elif filepath.suffix == ".png":
            return "image/png"
        elif filepath.suffix == ".webp":
            return "image/webp"
        elif filepath.suffix == ".eml":
            return "message/rfc822"
        else:
            return "unknown"
    else:
        return "A verbose string that describes the contents of the file"


# Обработка через плагины; реестр подменен на DummyParser
@mock.patch("documents.consumer.magic.from_file", fake_magic_from_file)
class TestConsumer(
    DirectoriesMixin,
    FileSystemAssertsMixin,
    GetConsumerMixin,
    TestCase,
):
    # Первое и последнее сообщения прогресса
    def _assert_first_last_send_progress(
        self,
        first_status=ProgressStatusOptions.STARTED,
        last_status=ProgressStatusOptions.SUCCESS,
        first_progress=0,
        first_progress_max=100,
        last_progress=100,
        last_progress_max=100,
    ) -> None:
        self.assertGreaterEqual(len(self.status.payloads), 2)

        payload = self.status.payloads[0]
        self.assertEqual(payload["data"]["current_progress"], first_progress)
        self.assertEqual(payload["data"]["max_progress"], first_progress_max)
        self.assertEqual(payload["data"]["status"], first_status)

        payload = self.status.payloads[-1]

        self.assertEqual(payload["data"]["current_progress"], last_progress)
        self.assertEqual(payload["data"]["max_progress"], last_progress_max)
        self.assertEqual(payload["data"]["status"], last_status)

    def setUp(self) -> None:
        super().setUp()

        patcher = mock.patch("documents.consumer.get_parser_registry")
        mock_registry = patcher.start()
        mock_registry.return_value.get_parser_for_file.return_value = DummyParser
        self.addCleanup(patcher.stop)

    # Копия SIMPLE_DIGITAL_PDF в scratch под именем sample.pdf
    def get_test_file(self):
        src = SIMPLE_DIGITAL_PDF
        dst = self.dirs.scratch_dir / "sample.pdf"
        shutil.copy(src, dst)
        return dst

    # Копия MULTI_PAGE_IMAGES_PDF - другой файл с другой суммой
    def get_test_archive_file(self):
        src = MULTI_PAGE_IMAGES_PDF
        dst = self.dirs.scratch_dir / "sample_archive.pdf"
        shutil.copy(src, dst)
        return dst

    # Файл ._sample.pdf от macOS удаляется вместе с оригиналом
    @override_settings(FILENAME_FORMAT=None)
    def testDeleteMacFiles(self) -> None:
        # https://github.com/jonaswinkler/paperless-ng/discussions/1037

        filename = self.get_test_file()
        shadow_file = Path(self.dirs.scratch_dir) / "._sample.pdf"

        shutil.copy(filename, shadow_file)

        self.assertIsFile(shadow_file)

        with self.get_consumer(filename) as consumer:
            consumer.run()

            document = Document.objects.first()
            assert document is not None

        self.assertIsNotNone(document)

        self.assertIsFile(document.source_path)

        self.assertIsNotFile(shadow_file)
        self.assertIsNotFile(filename)

    # Заголовок из переопределенного имени файла
    def testOverrideFilename(self) -> None:
        filename = self.get_test_file()
        override_filename = "Statement for November.pdf"

        with self.get_consumer(
            filename,
            DocumentMetadataOverrides(filename=override_filename),
        ) as consumer:
            consumer.run()

            document = Document.objects.first()
            assert document is not None

        self.assertIsNotNone(document)

        self.assertEqual(document.title, "Statement for November")

        self._assert_first_last_send_progress()

    # Нет файла - ошибка File not found
    def testNotAFile(self) -> None:
        with self.assertRaisesMessage(ConsumerError, "File not found"):
            with self.get_consumer(Path("non-existing-file")) as consumer:
                consumer.run()
        self._assert_first_last_send_progress(last_status="FAILED")

    # Дубликат без CONSUMER_DELETE_DUPLICATES все равно принимается
    def testDuplicates1(self) -> None:
        with self.get_consumer(self.get_test_file()) as consumer:
            consumer.run()

        with self.get_consumer(self.get_test_file()) as consumer:
            consumer.run()

        self.assertEqual(Document.objects.count(), 2)
        self._assert_first_last_send_progress()

    # Второй файл совпадает с архивом первого документа - тоже принимается
    def testDuplicates2(self) -> None:
        with self.get_consumer(self.get_test_file()) as consumer:
            consumer.run()

        with self.get_consumer(self.get_test_archive_file()) as consumer:
            consumer.run()

        self.assertEqual(Document.objects.count(), 2)
        self._assert_first_last_send_progress()

    # То же в обратном порядке - без ошибок
    def testDuplicates3(self) -> None:
        with self.get_consumer(self.get_test_archive_file()) as consumer:
            consumer.run()
        with self.get_consumer(self.get_test_file()) as consumer:
            consumer.run()

    # Дубликат документа из корзины принимается
    def testDuplicateInTrash(self) -> None:
        with self.get_consumer(self.get_test_file()) as consumer:
            consumer.run()

        Document.objects.all().delete()

        with self.get_consumer(self.get_test_file()) as consumer:
            consumer.run()

        self.assertEqual(Document.objects.count(), 1)

    # Нет парсера - Unsupported mime type
    @mock.patch("documents.consumer.get_parser_registry")
    def testNoParsers(self, m) -> None:
        m.return_value.get_parser_for_file.return_value = None

        with self.assertRaisesMessage(
            ConsumerError,
            "sample.pdf: Unsupported mime type application/pdf",
        ):
            with self.get_consumer(self.get_test_file()) as consumer:
                consumer.run()

        self._assert_first_last_send_progress(last_status="FAILED")

    # ParseError парсера - ConsumerError
    @mock.patch("documents.consumer.get_parser_registry")
    def testFaultyParser(self, m) -> None:
        m.return_value.get_parser_for_file.return_value = FaultyParser

        with self.get_consumer(self.get_test_file()) as consumer:
            with self.assertRaisesMessage(
                ConsumerError,
                "sample.pdf: Error occurred while consuming document sample.pdf: Does not compute.",
            ):
                consumer.run()

        self._assert_first_last_send_progress(last_status="FAILED")

    # Любое исключение парсера - ConsumerError
    @mock.patch("documents.consumer.get_parser_registry")
    def testGenericParserException(self, m) -> None:
        m.return_value.get_parser_for_file.return_value = FaultyGenericExceptionParser

        with self.get_consumer(self.get_test_file()) as consumer:
            with self.assertRaisesMessage(
                ConsumerError,
                "sample.pdf: Unexpected error while consuming document sample.pdf: Generic exception.",
            ):
                consumer.run()

        self._assert_first_last_send_progress(last_status="FAILED")

    # Ошибка записи файла - откат транзакции, исходный файл на месте
    @mock.patch("documents.consumer.ConsumerPlugin._write")
    def testPostSaveError(self, m) -> None:
        filename = self.get_test_file()
        m.side_effect = OSError("NO.")

        with self.get_consumer(self.get_test_file()) as consumer:
            with self.assertRaisesMessage(
                ConsumerError,
                "sample.pdf: The following error occurred while storing document sample.pdf after parsing: NO.",
            ):
                consumer.run()

        self._assert_first_last_send_progress(last_status="FAILED")

        # file not deleted
        self.assertIsFile(filename)

        # Database empty
        self.assertEqual(Document.objects.all().count(), 0)

    # С CONSUMER_DELETE_DUPLICATES дубликат удаляется и не принимается
    @override_settings(CONSUMER_DELETE_DUPLICATES=True)
    def test_delete_duplicate(self) -> None:
        dst = self.get_test_file()
        self.assertIsFile(dst)

        with self.get_consumer(dst) as consumer:
            consumer.run()

            document = Document.objects.first()
            assert document is not None

        self._assert_first_last_send_progress()

        self.assertIsNotFile(dst)
        self.assertIsNotNone(document)

        dst = self.get_test_file()
        self.assertIsFile(dst)

        expected_message = (
            f"{dst.name}: Not consuming {dst.name}: "
            f"It is a duplicate of {document.title} (#{document.pk})"
        )

        with self.assertRaisesMessage(ConsumerError, expected_message):
            with self.get_consumer(dst) as consumer:
                consumer.run()

        self.assertIsNotFile(dst)
        self.assertEqual(Document.objects.count(), 1)
        self._assert_first_last_send_progress(last_status=ProgressStatusOptions.FAILED)

    # То же для документа в корзине, с пометкой в сообщении
    @override_settings(CONSUMER_DELETE_DUPLICATES=True)
    def test_delete_duplicate_in_trash(self) -> None:
        dst = self.get_test_file()
        with self.get_consumer(dst) as consumer:
            consumer.run()

        # Move the existing document to trash
        document = Document.objects.first()
        assert document is not None
        document.delete()

        dst = self.get_test_file()
        self.assertIsFile(dst)

        expected_message = (
            f"{dst.name}: Not consuming {dst.name}: "
            f"It is a duplicate of {document.title} (#{document.pk})"
            f" Note: existing document is in the trash."
        )

        with self.assertRaisesMessage(ConsumerError, expected_message):
            with self.get_consumer(dst) as consumer:
                consumer.run()

        self.assertIsNotFile(dst)
        self.assertEqual(Document.global_objects.count(), 1)
        self.assertEqual(Document.objects.count(), 0)

    # Без настройки дубликат принимается
    @override_settings(CONSUMER_DELETE_DUPLICATES=False)
    def test_no_delete_duplicate(self) -> None:
        dst = self.get_test_file()
        self.assertIsFile(dst)

        with self.get_consumer(dst) as consumer:
            consumer.run()

            document = Document.objects.first()
            assert document is not None

        self._assert_first_last_send_progress()

        self.assertIsNotFile(dst)
        self.assertIsNotNone(document)

        dst = self.get_test_file()
        self.assertIsFile(dst)

        with self.get_consumer(dst) as consumer:
            consumer.run()

        self.assertIsNotFile(dst)
        self.assertEqual(Document.objects.count(), 2)
        self._assert_first_last_send_progress()

    # 3.1/5
    # PDF с MIME application/octet-stream: перед выбором парсера вызван qpdf --replace-input
    @mock.patch("documents.consumer.get_parser_registry")
    @mock.patch("documents.consumer.run_subprocess")
    def test_try_to_clean_invalid_pdf(self, m, mock_registry) -> None:
        mock_registry.return_value.get_parser_for_file.return_value = None
        shutil.copy(
            Path(__file__).parent / "samples" / "invalid_pdf.pdf",
            settings.CONSUMPTION_DIR / "invalid_pdf.pdf",
        )
        with self.get_consumer(
            settings.CONSUMPTION_DIR / "invalid_pdf.pdf",
        ) as consumer:
            # fails because no qpdf
            self.assertRaises(ConsumerError, consumer.run)

            m.assert_called_once()

            args, _ = m.call_args

            command = args[0]

            self.assertEqual(command[0], "qpdf")
            self.assertEqual(command[1], "--replace-input")
    # 3.1/5
# 2/3


# 3.1/6
# Дата created из текста или имени файла; настоящий парсер OCR на образцах 0000005/0000006.pdf
@mock.patch("documents.consumer.magic.from_file", fake_magic_from_file)
class TestConsumerCreatedDate(DirectoriesMixin, GetConsumerMixin, TestCase):
    def setUp(self) -> None:
        super().setUp()

    def test_consume_date_from_content(self) -> None:
        """
        GIVEN:
            - File content with date in DMY (default) format

        THEN:
            - Should parse the date from the file content
        """
        src = (
            Path(__file__).parent
            / "samples"
            / "documents"
            / "originals"
            / "0000005.pdf"
        )
        dst = self.dirs.scratch_dir / "sample.pdf"
        shutil.copy(src, dst)

        with self.get_consumer(dst) as consumer:
            consumer.run()

            document = Document.objects.first()
            assert document is not None

        self.assertEqual(
            document.created,
            datetime.date(1996, 2, 20),
        )

    @override_settings(FILENAME_DATE_ORDER="YMD")
    def test_consume_date_from_filename(self) -> None:
        """
        GIVEN:
            - File content with date in DMY (default) format
            - Filename with date in YMD format

        THEN:
            - Should parse the date from the filename
        """
        src = (
            Path(__file__).parent
            / "samples"
            / "documents"
            / "originals"
            / "0000005.pdf"
        )
        dst = self.dirs.scratch_dir / "Scan - 2022-02-01.pdf"
        shutil.copy(src, dst)

        with self.get_consumer(dst) as consumer:
            consumer.run()

            document = Document.objects.first()
            assert document is not None

        self.assertEqual(
            document.created,
            datetime.date(2022, 2, 1),
        )

    def test_consume_date_filename_date_use_content(self) -> None:
        """
        GIVEN:
            - File content with date in DMY (default) format
            - Filename date parsing disabled
            - Filename with date in YMD format

        THEN:
            - Should parse the date from the content
        """
        src = (
            Path(__file__).parent
            / "samples"
            / "documents"
            / "originals"
            / "0000005.pdf"
        )
        dst = self.dirs.scratch_dir / "Scan - 2022-02-01.pdf"
        shutil.copy(src, dst)

        with self.get_consumer(dst) as consumer:
            consumer.run()

            document = Document.objects.first()
            assert document is not None

        self.assertEqual(
            document.created,
            datetime.date(1996, 2, 20),
        )

    @override_settings(
        IGNORE_DATES=(datetime.date(2010, 12, 13), datetime.date(2011, 11, 12)),
    )
    def test_consume_date_use_content_with_ignore(self) -> None:
        """
        GIVEN:
            - File content with dates in DMY (default) format
            - File content includes ignored dates

        THEN:
            - Should parse the date from the filename
        """
        src = (
            Path(__file__).parent
            / "samples"
            / "documents"
            / "originals"
            / "0000006.pdf"
        )
        dst = self.dirs.scratch_dir / "0000006.pdf"
        shutil.copy(src, dst)

        with self.get_consumer(dst) as consumer:
            consumer.run()

            document = Document.objects.first()
            assert document is not None

        self.assertEqual(
            document.created,
            datetime.date(1997, 2, 20),
        )
# 3.1/6


# 3.1/3
# Pre-consume script с настоящим парсером на 0000005.pdf (documents/tests/samples)
class PreConsumeTestCase(DirectoriesMixin, GetConsumerMixin, TestCase):
    def setUp(self) -> None:
        super().setUp()
        src = (
            Path(__file__).parent
            / "samples"
            / "documents"
            / "originals"
            / "0000005.pdf"
        )
        self.test_file = self.dirs.scratch_dir / "sample.pdf"
        shutil.copy(src, self.test_file)

    @mock.patch("documents.consumer.run_subprocess")
    @override_settings(PRE_CONSUME_SCRIPT=None)
    def test_no_pre_consume_script(self, m) -> None:
        with self.get_consumer(self.test_file) as c:
            c.run()
            # Verify no pre-consume script subprocess was invoked
            # (run_subprocess may still be called by pdf_born_digital_text via pdftotext)
            script_calls = [
                call
                for call in m.call_args_list
                if call.args and call.args[0] and call.args[0][0] not in ("pdftotext",)
            ]
            self.assertEqual(script_calls, [])

    @mock.patch("documents.consumer.run_subprocess")
    @override_settings(PRE_CONSUME_SCRIPT="does-not-exist")
    def test_pre_consume_script_not_found(self, m) -> None:
        with self.get_consumer(self.test_file) as c:
            self.assertRaises(ConsumerError, c.run)
            m.assert_not_called()

    @mock.patch("documents.consumer.run_subprocess")
    def test_pre_consume_script(self, m) -> None:
        with tempfile.NamedTemporaryFile() as script:
            with override_settings(PRE_CONSUME_SCRIPT=script.name):
                with self.get_consumer(self.test_file) as c:
                    c.run()

                    self.assertTrue(m.called)

                    # Find the call that invoked the pre-consume script
                    # (run_subprocess may also be called by pdf_born_digital_text via pdftotext)
                    script_call = next(
                        call
                        for call in m.call_args_list
                        if call.args and call.args[0] and call.args[0][0] == script.name
                    )
                    args, _ = script_call

                    command = args[0]
                    environment = args[1]

                    self.assertEqual(command[0], script.name)
                    self.assertEqual(len(command), 1)

                    subset = {
                        "DOCUMENT_SOURCE_PATH": str(c.input_doc.original_file),
                        "DOCUMENT_WORKING_PATH": str(c.working_copy),
                        "TASK_ID": c.task_id,
                    }
                    self.assertDictEqual(environment, {**environment, **subset})

    def test_script_with_output(self) -> None:
        """
        GIVEN:
            - A script which outputs to stdout and stderr
        WHEN:
            - The script is executed as a consume script
        THEN:
            - The script's outputs are logged
        """
        with tempfile.NamedTemporaryFile(mode="w") as script:
            # Write up a little script
            with script.file as outfile:
                outfile.write("#!/usr/bin/env bash\n")
                outfile.write("echo This message goes to stdout\n")
                outfile.write("echo This message goes to stderr >&2")

            # Make the file executable
            st = Path(script.name).stat()
            Path(script.name).chmod(st.st_mode | stat.S_IEXEC)

            with override_settings(PRE_CONSUME_SCRIPT=script.name):
                with self.assertLogs("paperless.consumer", level="INFO") as cm:
                    with self.get_consumer(self.test_file) as c:
                        c.run()
                    self.assertIn(
                        "INFO:paperless.consumer:This message goes to stdout",
                        cm.output,
                    )
                    self.assertIn(
                        "WARNING:paperless.consumer:This message goes to stderr",
                        cm.output,
                    )

    def test_script_exit_non_zero(self) -> None:
        """
        GIVEN:
            - A script which exits with a non-zero exit code
        WHEN:
            - The script is executed as a pre-consume script
        THEN:
            - A ConsumerError is raised
        """
        with tempfile.NamedTemporaryFile(mode="w") as script:
            # Write up a little script
            with script.file as outfile:
                outfile.write("#!/usr/bin/env bash\n")
                outfile.write("exit 100\n")

            # Make the file executable
            st = Path(script.name).stat()
            Path(script.name).chmod(st.st_mode | stat.S_IEXEC)

            with override_settings(PRE_CONSUME_SCRIPT=script.name):
                with self.get_consumer(self.test_file) as c:
                    self.assertRaises(
                        ConsumerError,
                        c.run,
                    )
# 3.1/3


# 3.2/3
# Режим удалённого OCR и запрос workflow -> allow_remote в реестр; реестр подменён
class TestConsumerRemoteOCR(
    DirectoriesMixin,
    FileSystemAssertsMixin,
    GetConsumerMixin,
    TestCase,
):
    """
    The consumer resolves the remote OCR mode and the per-document request from
    workflows into the allow_remote flag it hands to the parser registry.
    """

    # Подмена реестра: всегда DummyParser, запоминает аргументы вызова
    def setUp(self) -> None:
        super().setUp()

        patcher = mock.patch("documents.consumer.get_parser_registry")
        self.mock_registry = patcher.start()
        self.mock_registry.return_value.get_parser_for_file.return_value = DummyParser
        self.addCleanup(patcher.stop)

    # Принимает копию SIMPLE_DIGITAL_PDF, возвращает allow_remote из вызова get_parser_for_file
    def _consume(self, *, overrides: DocumentMetadataOverrides | None = None) -> bool:
        src = SIMPLE_DIGITAL_PDF
        dst = self.dirs.scratch_dir / "sample.pdf"
        shutil.copy(src, dst)

        with self.get_consumer(dst, overrides=overrides) as consumer:
            consumer.run()

        _, kwargs = self.mock_registry.return_value.get_parser_for_file.call_args
        return kwargs["allow_remote"]

    @override_settings(REMOTE_OCR_MODE="always")
    def test_always_mode_allows_remote(self) -> None:
        """
        GIVEN: Remote OCR mode is 'always'.
        WHEN:  A document is consumed without any workflow asking for it.
        THEN:  The registry is allowed to pick the remote parser.
        """
        self.assertTrue(self._consume())

    @override_settings(REMOTE_OCR_MODE="workflow_only")
    def test_workflow_only_mode_denies_remote_by_default(self) -> None:
        """
        GIVEN: Remote OCR mode is 'workflow_only'.
        WHEN:  A document is consumed and nothing asked for remote OCR.
        THEN:  The remote parser is excluded.
        """
        self.assertFalse(self._consume())

    @override_settings(REMOTE_OCR_MODE="workflow_only")
    def test_workflow_only_mode_allows_remote_when_requested(self) -> None:
        """
        GIVEN: Remote OCR mode is 'workflow_only'.
        WHEN:  A workflow set remote_ocr on the metadata overrides.
        THEN:  The registry is allowed to pick the remote parser.
        """
        self.assertTrue(
            self._consume(overrides=DocumentMetadataOverrides(remote_ocr=True)),
        )
# 3.2/3


# 2/3
# DocumentMetadataOverrides.update
class TestMetadataOverrides(TestCase):
    # skip_asn_if_exists переносится
    def test_update_skip_asn_if_exists(self) -> None:
        base = DocumentMetadataOverrides()
        incoming = DocumentMetadataOverrides(skip_asn_if_exists=True)
        base.update(incoming)
        self.assertTrue(base.skip_asn_if_exists)

    # remote_ocr переносится
    def test_update_remote_ocr(self) -> None:
        base = DocumentMetadataOverrides()
        base.update(DocumentMetadataOverrides(remote_ocr=True))
        self.assertTrue(base.remote_ocr)

    def test_update_remote_ocr_is_not_unset(self) -> None:
        """
        A later workflow that says nothing must not undo an earlier one that
        asked for remote OCR.
        """
        base = DocumentMetadataOverrides(remote_ocr=True)
        base.update(DocumentMetadataOverrides())
        self.assertTrue(base.remote_ocr)

    # actor_id и version_label заменяются
    def test_update_actor_and_version_label(self) -> None:
        base = DocumentMetadataOverrides(
            actor_id=1,
            version_label="root",
        )
        incoming = DocumentMetadataOverrides(
            actor_id=2,
            version_label="v2",
        )
        base.update(incoming)
        self.assertEqual(base.actor_id, 2)
        self.assertEqual(base.version_label, "v2")
# 2/3
