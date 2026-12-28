# файл 3.1/7
# 3.1/7
# аннотации типов не вычисляются при загрузке модуля
from __future__ import annotations

# копирование образцов
import shutil
# пути к папкам
from pathlib import Path

# маркер management
import pytest
# запуск команды
from django.core.management import call_command
# тесты с базой
from django.test import TestCase
# настройки на класс
from django.test import override_settings

# документы (documents/models.py)
from documents.models import Document
# задача пересоздания архива (documents/tasks.py)
from documents.tasks import update_document_content_maybe_archive_file
# assertIsFile (paperless_testing/assertions.py)
from paperless_testing.assertions import FileSystemAssertsMixin
# временные папки (paperless_testing/dirs.py)
from paperless_testing.dirs import DirectoriesMixin
# PDF-образец (paperless_testing/samples.py)
from paperless_testing.samples import SIMPLE_DIGITAL_PDF

sample_file: Path = SIMPLE_DIGITAL_PDF


# Команда document_archiver и задача update_document_content_maybe_archive_file
@pytest.mark.management
@override_settings(
    FILENAME_FORMAT="{correspondent}/{title}",
    ARCHIVE_FILE_GENERATION="always",
)
class TestArchiver(DirectoriesMixin, FileSystemAssertsMixin, TestCase):
    # Один PDF-документ без файлов
    def make_models(self):
        return Document.objects.create(
            checksum="A",
            title="A",
            content="first document",
            mime_type="application/pdf",
        )

    # команда отрабатывает на одном документе
    def test_archiver(self) -> None:
        doc = self.make_models()
        shutil.copy(sample_file, Path(self.dirs.originals_dir) / f"{doc.id:07}.pdf")

        call_command("document_archiver", "--processes", "1", skip_checks=True)

    # нет парсера для MIME - архива нет, оригинал на месте
    def test_unknown_mime_type(self) -> None:
        doc = self.make_models()
        doc.mime_type = "sdgfh"
        doc.save()
        shutil.copy(sample_file, doc.source_path)

        update_document_content_maybe_archive_file(doc.pk)

        doc = Document.objects.get(id=doc.id)

        self.assertIsNotNone(doc.checksum)
        self.assertIsNone(doc.archive_checksum)
        self.assertIsNone(doc.archive_filename)
        self.assertIsFile(doc.source_path)
# 3.1/7
