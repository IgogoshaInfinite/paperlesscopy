# файл 3.2/3
# 3.2/3
# подмена реестра парсеров
from unittest import mock

# тесты с базой данных
from django.test import TestCase
# REMOTE_OCR_MODE в тестах
from django.test import override_settings

# проверяемая задача (documents/tasks.py)
from documents import tasks
# документ для задачи (documents/models.py)
from documents.models import Document
# временные папки и настройки (paperless_testing/dirs.py)
from paperless_testing.dirs import DirectoriesMixin


# Режим удалённого OCR и параметр remote_ocr -> allow_remote; реестр подменён
class TestUpdateContentRemoteOCR(DirectoriesMixin, TestCase):
    """
    Consumption workflows do not run on reprocess, so the remote parser is
    used only in 'always' mode or when the caller explicitly asks for it.
    """

    # Реестр без парсера (задача сразу выходит) и документ в базе
    def setUp(self) -> None:
        super().setUp()

        patcher = mock.patch("documents.tasks.get_parser_registry")
        self.mock_registry = patcher.start()
        self.mock_registry.return_value.get_parser_for_file.return_value = None
        self.addCleanup(patcher.stop)

        self.doc = Document.objects.create(
            title="test",
            content="my document",
            checksum="wow",
            mime_type="application/pdf",
        )

    # Запускает задачу, возвращает allow_remote из вызова get_parser_for_file
    def _allow_remote(self, **kwargs) -> bool:
        tasks.update_document_content_maybe_archive_file(self.doc.pk, **kwargs)
        _, call_kwargs = self.mock_registry.return_value.get_parser_for_file.call_args
        return call_kwargs["allow_remote"]

    # always - разрешено без запроса
    @override_settings(REMOTE_OCR_MODE="always")
    def test_always_mode_allows_remote(self) -> None:
        self.assertTrue(self._allow_remote())

    # workflow_only без запроса - запрещено
    @override_settings(REMOTE_OCR_MODE="workflow_only")
    def test_workflow_only_mode_denies_remote_by_default(self) -> None:
        self.assertFalse(self._allow_remote())

    # workflow_only и remote_ocr=True - разрешено
    @override_settings(REMOTE_OCR_MODE="workflow_only")
    def test_workflow_only_mode_allows_remote_when_requested(self) -> None:
        self.assertTrue(self._allow_remote(remote_ocr=True))
# 3.2/3
