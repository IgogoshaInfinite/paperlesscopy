# файл 2/5
# 2/5
# журнал paperless.tasks
import logging
# перенос архива и миниатюры на место
import shutil  # 3.1/7
# временная папка задачи
from pathlib import Path
# временная папка для плагинов
from tempfile import TemporaryDirectory

# тип self у задачи с bind=True
from celery import Task
# задача Celery без привязки к приложению
from celery import shared_task
# SCRATCH_DIR, MEDIA_LOCK
from django.conf import settings
# обновление полей документа одной транзакцией
from django.db import transaction  # 3.1/7
# блокировка папки media между процессами
from filelock import FileLock  # 3.1/7

# отказ из-за дубликата (documents/consumer.py)
from documents.consumer import ConsumeFileDuplicateError
# основной плагин (documents/consumer.py)
from documents.consumer import ConsumerPlugin
# плагин проверок (documents/consumer.py)
from documents.consumer import ConsumerPreflightPlugin
# нужна ли архивная PDF/A (documents/consumer.py)
from documents.consumer import should_produce_archive  # 3.1/7
# входной документ (documents/data_models.py)
from documents.data_models import ConsumableDocument
# результат при дубликате (documents/data_models.py)
from documents.data_models import ConsumeFileDuplicateResult
# результат при успехе (documents/data_models.py)
from documents.data_models import ConsumeFileSuccessResult
# переопределения (documents/data_models.py)
from documents.data_models import DocumentMetadataOverrides
# папка под архив (documents/file_handling.py)
from documents.file_handling import create_source_path_directory  # 3.1/7
# свободное имя архива (documents/file_handling.py)
from documents.file_handling import generate_unique_filename  # 3.1/7
# модель документа (documents/models.py)
from documents.models import Document  # 3.1/7
# тип класса плагина (documents/plugins/base.py)
from documents.plugins.base import ConsumeTaskPlugin
# прогресс через channels (documents/plugins/helpers.py)
from documents.plugins.helpers import ProgressManager
# статус FAILED (documents/plugins/helpers.py)
from documents.plugins.helpers import ProgressStatusOptions
# контрольная сумма архива (documents/utils.py)
from documents.utils import compute_checksum  # 3.1/7
# режим удалённого OCR (paperless/config.py)
from paperless.config import RemoteOCRConfig  # 3.2/3
# ID задачи для журнала (paperless/logging.py)
from paperless.logging import consume_task_id
# контекст парсера (paperless/parsers/__init__.py)
from paperless.parsers import ParserContext  # 3.1/7
# выбор парсера (paperless/parsers/registry.py)
from paperless.parsers.registry import get_parser_registry  # 3.1/7

logger = logging.getLogger("paperless.tasks")


# Прием одного файла: плагины по очереди с общим ProgressManager и временной папкой
@shared_task(bind=True)
def consume_file(
    self: Task,
    input_doc: ConsumableDocument,
    overrides: DocumentMetadataOverrides | None = None,
) -> (
    ConsumeFileSuccessResult
    | ConsumeFileDuplicateResult
    | None
):
    token = consume_task_id.set((self.request.id or "")[:8])
    try:
        # Default no overrides
        if overrides is None:
            overrides = DocumentMetadataOverrides()

        plugins: list[type[ConsumeTaskPlugin]] = [
            ConsumerPreflightPlugin,
            ConsumerPlugin,
        ]

        with (
            ProgressManager(
                overrides.filename or input_doc.original_file.name,
                self.request.id,
            ) as status_mgr,
            TemporaryDirectory(dir=settings.SCRATCH_DIR) as tmp_dir,
        ):
            tmp_dir = Path(tmp_dir)
            msg = None
            for plugin_class in plugins:
                plugin_name = plugin_class.NAME

                plugin = plugin_class(
                    input_doc,
                    overrides,
                    status_mgr,
                    tmp_dir,
                    self.request.id,
                )

                if not plugin.able_to_run:
                    logger.debug(f"Skipping plugin {plugin_name}")
                    continue

                try:
                    logger.debug(f"Executing plugin {plugin_name}")
                    plugin.setup()

                    msg = plugin.run()

                    if msg is not None:
                        logger.info(f"{plugin_name} completed with: {msg}")
                    else:
                        logger.info(f"{plugin_name} completed with no message")

                    overrides = plugin.metadata

                except ConsumeFileDuplicateError as e:
                    logger.info(f"{plugin_name} rejected duplicate: {e}")
                    return ConsumeFileDuplicateResult(
                        duplicate_of=e.duplicate_id,
                        duplicate_in_trash=e.in_trash,
                    )

                except Exception as e:
                    logger.exception(f"{plugin_name} failed: {e}")
                    status_mgr.send_progress(
                        ProgressStatusOptions.FAILED,
                        f"{e}",
                        100,
                        100,
                    )
                    raise

                finally:
                    plugin.cleanup()

        return msg
    finally:
        consume_task_id.reset(token)
# 2/5


# 3.1/7
# Заново текст, миниатюра и (если нужно) архив уже принятого документа; вызывает команда
# document_archiver (documents/management/commands/document_archiver.py), позже - API (этап 7.2)
# Параметр remote_ocr и второй абзац docstring - шаг 3.2/3
@shared_task
def update_document_content_maybe_archive_file(
    document_id,
    *,  # 3.2/3
    remote_ocr: bool = False,  # 3.2/3
) -> None:
    """
    Re-creates OCR content and thumbnail for a document, and archive file if
    it exists.

    Remote OCR is used only when the engine is configured to handle everything
    or if explicitly asked for via ``remote_ocr``.
    """
    document = Document.objects.get(id=document_id)

    mime_type = document.mime_type

    parser_class = get_parser_registry().get_parser_for_file(
        mime_type,
        document.original_filename or "",
        document.source_path,
        allow_remote=remote_ocr or RemoteOCRConfig().remote_ocr_by_default,  # 3.2/3
    )

    if not parser_class:
        logger.error(
            f"No parser found for mime type {mime_type}, cannot "
            f"archive document {document} (ID: {document_id})",
        )
        return

    with parser_class() as parser:
        parser.configure(ParserContext())

        try:
            produce_archive = should_produce_archive(
                parser,
                mime_type,
                document.source_path,
            )
            parser.parse(
                document.source_path,
                mime_type,
                produce_archive=produce_archive,
            )

            thumbnail = parser.get_thumbnail(document.source_path, mime_type)

            with transaction.atomic():
                if parser.get_archive_path():
                    checksum = compute_checksum(parser.get_archive_path())
                    # I'm going to save first so that in case the file move
                    # fails, the database is rolled back.
                    # We also don't use save() since that triggers the filehandling
                    # logic, and we don't want that yet (file not yet in place)
                    document.archive_filename = generate_unique_filename(
                        document,
                        archive_filename=True,
                    )
                    Document.objects.filter(pk=document.pk).update(
                        archive_checksum=checksum,
                        content=parser.get_text(),
                        archive_filename=document.archive_filename,
                    )
                else:
                    Document.objects.filter(pk=document.pk).update(
                        content=parser.get_text(),
                    )

                with FileLock(settings.MEDIA_LOCK):
                    if parser.get_archive_path():
                        create_source_path_directory(document.archive_path)
                        shutil.move(parser.get_archive_path(), document.archive_path)
                    shutil.move(thumbnail, document.thumbnail_path)

        except Exception:
            logger.exception(
                f"Error while parsing document {document} (ID: {document_id})",
            )
# 3.1/7
