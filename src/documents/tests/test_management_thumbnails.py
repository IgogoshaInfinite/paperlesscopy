# файл 3.1/7
# 3.1/7
# копирование образцов
import shutil
# путь к образцу с паролем
from pathlib import Path
# подмена shutil.move
from unittest import mock

# маркер management
import pytest
# запуск команды
from django.core.management import call_command
# тесты с базой
from django.test import TestCase

# миниатюра одного документа (commands/document_thumbnails.py)
from documents.management.commands.document_thumbnails import _process_document
# документы (documents/models.py)
from documents.models import Document
# миниатюра по умолчанию (documents/parsers.py)
from documents.parsers import get_default_thumbnail
# assertIsFile (paperless_testing/assertions.py)
from paperless_testing.assertions import FileSystemAssertsMixin
# временные папки (paperless_testing/dirs.py)
from paperless_testing.dirs import DirectoriesMixin
# PDF-образец (paperless_testing/samples.py)
from paperless_testing.samples import SIMPLE_DIGITAL_PDF


# Команда document_thumbnails и _process_document
@pytest.mark.management
class TestMakeThumbnails(DirectoriesMixin, FileSystemAssertsMixin, TestCase):
    # Три документа: два обычных PDF и PDF с паролем
    def make_models(self) -> None:
        self.d1 = Document.objects.create(
            checksum="A",
            title="A",
            content="first document",
            mime_type="application/pdf",
            filename="test.pdf",
        )
        shutil.copy(
            SIMPLE_DIGITAL_PDF,
            self.d1.source_path,
        )

        self.d2 = Document.objects.create(
            checksum="B",
            title="B",
            content="second document",
            mime_type="application/pdf",
            filename="test2.pdf",
        )
        shutil.copy(
            SIMPLE_DIGITAL_PDF,
            self.d2.source_path,
        )

        self.d3 = Document.objects.create(
            checksum="C",
            title="C",
            content="third document",
            mime_type="application/pdf",
            filename="test3.pdf",
        )
        shutil.copy(
            Path(__file__).parent / "samples" / "password-is-test.pdf",
            self.d3.source_path,
        )

    def setUp(self) -> None:
        super().setUp()
        self.make_models()

    # миниатюра создаётся
    def test_process_document(self) -> None:
        self.assertIsNotFile(self.d1.thumbnail_path)
        _process_document(self.d1.id)
        self.assertIsFile(self.d1.thumbnail_path)

    # PDF с паролем: копия миниатюры по умолчанию, сама она на месте
    def test_process_document_password_protected(self) -> None:
        self.assertIsFile(get_default_thumbnail())
        self.assertIsNotFile(self.d3.thumbnail_path)
        _process_document(self.d3.id)
        # Ensure default thumbnail is still there
        self.assertIsFile(get_default_thumbnail())
        self.assertIsFile(self.d3.thumbnail_path)

    # нет парсера для MIME - миниатюра не переносится
    @mock.patch("documents.management.commands.document_thumbnails.shutil.move")
    def test_process_document_invalid_mime_type(self, m: mock.Mock) -> None:
        self.d1.mime_type = "asdasdasd"
        self.d1.save()

        # .save() triggers filename handling
        m.reset_mock()

        _process_document(self.d1.id)

        # Not called during processing of document
        m.assert_not_called()

    # команда без -d: миниатюры у всех
    def test_command(self) -> None:
        self.assertIsNotFile(self.d1.thumbnail_path)
        self.assertIsNotFile(self.d2.thumbnail_path)
        call_command("document_thumbnails", "--processes", "1", skip_checks=True)
        self.assertIsFile(self.d1.thumbnail_path)
        self.assertIsFile(self.d2.thumbnail_path)

    # команда с -d: миниатюра только у одного
    def test_command_documentid(self) -> None:
        self.assertIsNotFile(self.d1.thumbnail_path)
        self.assertIsNotFile(self.d2.thumbnail_path)
        call_command(
            "document_thumbnails",
            "--processes",
            "1",
            "-d",
            f"{self.d1.id}",
            skip_checks=True,
        )
        self.assertIsFile(self.d1.thumbnail_path)
        self.assertIsNotFile(self.d2.thumbnail_path)
# 3.1/7
