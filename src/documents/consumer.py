# файл 2/3
# 2/3
# дата создания из времени изменения файла
import datetime
# журнал решения об архиве (should_produce_archive)
import logging  # 3.1/4
# окружение для скрипта
import os  # 2/4
# копирование файлов в _write
import shutil
# рабочая папка обработки
import tempfile
# короткие сообщения статуса
from enum import StrEnum
# пути к файлам
from pathlib import Path
# импорты ниже только для проверки типов
from typing import TYPE_CHECKING
# неизменяемое имя журнала
from typing import Final

# MIME-тип рабочей копии
import magic
# SCRATCH_DIR, MEDIA_LOCK, каталоги файлов, CONSUMER_DELETE_DUPLICATES
from django.conf import settings
# сохранение документа и файлов одной транзакцией
from django.db import transaction
# условие поиска дубликатов
from django.db.models import Q
# часовой пояс для даты из файла
from django.utils import timezone
# блокировка папки media между процессами
from filelock import FileLock

# входной документ (documents/data_models.py)
from documents.data_models import ConsumableDocument
# результат обработки (documents/data_models.py)
from documents.data_models import ConsumeFileSuccessResult
# переопределения полей (documents/data_models.py)
from documents.data_models import DocumentMetadataOverrides
# папка под файл документа (documents/file_handling.py)
from documents.file_handling import create_source_path_directory
# свободное имя файла (documents/file_handling.py)
from documents.file_handling import generate_unique_filename
# self.log с group (documents/loggers.py)
from documents.loggers import LoggingMixin
# модель документа (documents/models.py)
from documents.models import Document
# ошибка разбора (documents/parsers.py)
from documents.parsers import ParseError
# плагин всегда может работать (documents/plugins/base.py)
from documents.plugins.base import AlwaysRunPluginMixin
# интерфейс плагина (documents/plugins/base.py)
from documents.plugins.base import ConsumeTaskPlugin
# плагин без cleanup (documents/plugins/base.py)
from documents.plugins.base import NoCleanupPluginMixin
# плагин без setup (documents/plugins/base.py)
from documents.plugins.base import NoSetupPluginMixin
# поиск даты в имени и тексте (documents/plugins/date_parsing)
from documents.plugins.date_parsing import get_date_parser  # 3.1/6
# тип менеджера прогресса (documents/plugins/helpers.py)
from documents.plugins.helpers import ProgressManager
# статусы прогресса (documents/plugins/helpers.py)
from documents.plugins.helpers import ProgressStatusOptions
# контрольная сумма (documents/utils.py)
from documents.utils import compute_checksum
# копирование времени файла (documents/utils.py)
from documents.utils import copy_basic_file_stats
# копирование файла с временем (documents/utils.py)
from documents.utils import copy_file_with_basic_stats
# запуск скрипта (documents/utils.py)
from documents.utils import run_subprocess  # 2/4
# ARCHIVE_FILE_GENERATION из базы или окружения (paperless/config.py)
from paperless.config import OcrConfig  # 3.1/4
# режим удалённого OCR (paperless/config.py)
from paperless.config import RemoteOCRConfig  # 3.2/3
# варианты ARCHIVE_FILE_GENERATION (paperless/models.py)
from paperless.models import ArchiveFileGenerationChoices  # 3.1/4
# контекст для парсера (paperless/parsers/__init__.py)
from paperless.parsers import ParserContext
# тип класса парсера (paperless/parsers/__init__.py)
from paperless.parsers import ParserProtocol
# выбор парсера (paperless/parsers/registry.py)
from paperless.parsers.registry import get_parser_registry
# есть ли в PDF настоящий текст (paperless/parsers/utils.py, шаг 2)
from paperless.parsers.utils import pdf_born_digital_text  # 3.1/4

LOGGING_NAME: Final[str] = "paperless.consumer"


# Ошибка обработки; ее бросает _fail
class ConsumerError(Exception):
    pass


class ConsumeFileDuplicateError(ConsumerError):
    """Raised when a file is rejected because it duplicates an existing document."""

    def __init__(self, message: str, duplicate_id: int, *, in_trash: bool) -> None:
        super().__init__(message)
        self.duplicate_id = duplicate_id
        self.in_trash = in_trash


# Короткие сообщения прогресса; интерфейс переводит их для пользователя
class ConsumerStatusShortMessage(StrEnum):
    DOCUMENT_ALREADY_EXISTS = "document_already_exists"
    DOCUMENT_ALREADY_EXISTS_IN_TRASH = "document_already_exists_in_trash"
    FILE_NOT_FOUND = "file_not_found"
    PRE_CONSUME_SCRIPT_NOT_FOUND = "pre_consume_script_not_found"  # 2/4
    PRE_CONSUME_SCRIPT_ERROR = "pre_consume_script_error"  # 2/4
    NEW_FILE = "new_file"
    UNSUPPORTED_TYPE = "unsupported_type"
    PARSING_DOCUMENT = "parsing_document"
    GENERATING_THUMBNAIL = "generating_thumbnail"
    PARSE_DATE = "parse_date"  # 3.1/6
    SAVE_DOCUMENT = "save_document"
    FINISHED = "finished"
# 2/3


# 3.1/4
# Нужна ли архивная PDF/A; вызывается из ConsumerPlugin.run перед parse()
def should_produce_archive(
    parser: "ParserProtocol",
    mime_type: str,
    document_path: Path,
    log: logging.Logger | None = None,
) -> bool:
    """Return True if a PDF/A archive should be produced for this document.

    IMPORTANT: *parser* must be an instantiated parser, not the class.
    ``requires_pdf_rendition`` and ``can_produce_archive`` are instance
    ``@property`` methods — accessing them on the class returns the descriptor
    (always truthy).
    """
    _log = log or logging.getLogger(LOGGING_NAME)

    # Must produce a PDF so the frontend can display the original format at all.
    if parser.requires_pdf_rendition:
        _log.debug("Archive: yes - parser requires PDF rendition for frontend display")
        return True

    # Parser cannot produce an archive (e.g. TextDocumentParser).
    if not parser.can_produce_archive:
        _log.debug("Archive: no - parser cannot produce archives")
        return False

    generation = OcrConfig().archive_file_generation

    if generation == ArchiveFileGenerationChoices.ALWAYS:
        _log.debug("Archive: yes - ARCHIVE_FILE_GENERATION=always")
        return True
    if generation == ArchiveFileGenerationChoices.NEVER:
        _log.debug("Archive: no - ARCHIVE_FILE_GENERATION=never")
        return False

    # auto: produce archives for scanned/image documents; skip for born-digital PDFs.
    if mime_type.startswith("image/"):
        _log.debug("Archive: yes - image document, ARCHIVE_FILE_GENERATION=auto")
        return True
    if mime_type == "application/pdf":
        text, born_digital = pdf_born_digital_text(document_path, log=_log)
        text_length = len(text) if text else 0
        if born_digital:
            _log.debug(
                "Archive: no - born-digital PDF (text_length=%d),"
                " ARCHIVE_FILE_GENERATION=auto",
                text_length,
            )
            return False
        _log.debug(
            "Archive: yes - scanned/textless PDF (text_length=%d),"
            " ARCHIVE_FILE_GENERATION=auto",
            text_length,
        )
        return True
    _log.debug(
        "Archive: no - MIME type %r not eligible for auto archive generation",
        mime_type,
    )
    return False
# 3.1/4


# 2/3
# Общее для плагинов consumer: имя файла, отправка прогресса, ошибка
class ConsumerPluginMixin:
    if TYPE_CHECKING:
        from logging import Logger
        from logging import LoggerAdapter

        log: "LoggerAdapter"  # type: ignore[type-arg]

    def __init__(
        self,
        input_doc: ConsumableDocument,
        metadata: DocumentMetadataOverrides,
        status_mgr: ProgressManager,
        base_tmp_dir: Path,
        task_id: str,
    ) -> None:
        super().__init__(input_doc, metadata, status_mgr, base_tmp_dir, task_id)

        self.renew_logging_group()

        self.filename = self.metadata.filename or self.input_doc.original_file.name

    def _send_progress(
        self,
        current_progress: int,
        max_progress: int,
        status: ProgressStatusOptions,
        message: ConsumerStatusShortMessage | str | None = None,
        document_id=None,
    ) -> None:  # pragma: no cover
        self.status_mgr.send_progress(
            status,
            message,
            current_progress,
            max_progress,
            document_id=document_id,
            owner_id=self.metadata.owner_id if self.metadata.owner_id else None,
            users_can_view=(self.metadata.view_users or [])
            + (self.metadata.change_users or []),
            groups_can_view=(self.metadata.view_groups or [])
            + (self.metadata.change_groups or []),
        )

    def _fail(
        self,
        message: ConsumerStatusShortMessage | str,
        log_message: str | None = None,
        exc_info=None,
        exception: Exception | None = None,
    ):
        self._send_progress(100, 100, ProgressStatusOptions.FAILED, message)
        self.log.error(log_message or message, exc_info=exc_info)
        raise ConsumerError(f"{self.filename}: {log_message or message}") from exception


# Основной плагин: разбор файла парсером, запись документа и файлов
class ConsumerPlugin(
    AlwaysRunPluginMixin,
    NoSetupPluginMixin,
    NoCleanupPluginMixin,
    LoggingMixin,
    ConsumerPluginMixin,
    ConsumeTaskPlugin,
):
    logging_name = LOGGING_NAME
    # 2/3

    # 2/4
    def run_pre_consume_script(self) -> None:
        """
        If one is configured and exists, run the pre-consume script and
        handle its output and/or errors
        """
        if not settings.PRE_CONSUME_SCRIPT:
            return

        if not Path(settings.PRE_CONSUME_SCRIPT).is_file():
            self._fail(
                ConsumerStatusShortMessage.PRE_CONSUME_SCRIPT_NOT_FOUND,
                f"Configured pre-consume script "
                f"{settings.PRE_CONSUME_SCRIPT} does not exist.",
            )

        self.log.info(f"Executing pre-consume script {settings.PRE_CONSUME_SCRIPT}")

        working_file_path = str(self.working_copy)
        original_file_path = str(self.input_doc.original_file)

        script_env = os.environ.copy()
        script_env["DOCUMENT_SOURCE_PATH"] = original_file_path
        script_env["DOCUMENT_WORKING_PATH"] = working_file_path
        script_env["TASK_ID"] = self.task_id or ""

        try:
            run_subprocess(
                [
                    settings.PRE_CONSUME_SCRIPT,
                ],
                script_env,
                self.log,
            )

        except Exception as e:
            self._fail(
                ConsumerStatusShortMessage.PRE_CONSUME_SCRIPT_ERROR,
                f"Error while executing pre-consume script: {e}",
                exc_info=True,
                exception=e,
            )
    # 2/4

    # 2/3
    def run(self) -> "ConsumeFileSuccessResult":
        """
        Return the document object if it was successfully created.
        """

        # Preflight has already run including progress update to 0%
        self.log.info(f"Consuming {self.filename}")

        # For the actual work, copy the file into a tempdir
        with tempfile.TemporaryDirectory(
            prefix="paperless-ngx",
            dir=settings.SCRATCH_DIR,
        ) as tmpdir:
            self.working_copy = Path(tmpdir) / Path(self.filename)
            copy_file_with_basic_stats(self.input_doc.original_file, self.working_copy)
            self.unmodified_original = None

            # Determine the parser class.

            mime_type = magic.from_file(self.working_copy, mime=True)

            self.log.debug(f"Detected mime type: {mime_type}")

            # 2/3
            # 3.1/5
            if (
                Path(self.filename).suffix.lower() == ".pdf"
                and mime_type in settings.CONSUMER_PDF_RECOVERABLE_MIME_TYPES
            ):
                try:
                    # The file might be a pdf, but the mime type is wrong.
                    # Try to clean with qpdf
                    self.log.debug(
                        "Detected possible PDF with wrong mime type, trying to clean with qpdf",
                    )
                    run_subprocess(
                        [
                            "qpdf",
                            "--replace-input",
                            self.working_copy,
                        ],
                        logger=self.log,
                    )
                    mime_type = magic.from_file(self.working_copy, mime=True)
                    self.log.debug(f"Detected mime type after qpdf: {mime_type}")
                    # Save the original file for later
                    self.unmodified_original = (
                        Path(tmpdir) / Path("uo") / Path(self.filename)
                    )
                    self.unmodified_original.parent.mkdir(exist_ok=True)
                    copy_file_with_basic_stats(
                        self.input_doc.original_file,
                        self.unmodified_original,
                    )
                except Exception as e:
                    self.log.error(f"Error attempting to clean PDF: {e}")
            # 3.1/5

            # 3.2/3
            # Workflows have already run at this point, so the metadata knows
            # whether this document was singled out for remote OCR
            allow_remote = (
                self.metadata.remote_ocr or RemoteOCRConfig().remote_ocr_by_default
            )
            # 3.2/3
            # 2/3

            # Based on the mime type, get the parser for that type
            parser_class: type[ParserProtocol] | None = (
                get_parser_registry().get_parser_for_file(
                    mime_type,
                    self.filename,
                    self.working_copy,
                    allow_remote=allow_remote,  # 3.2/3
                )
            )
            if not parser_class:
                self._fail(
                    ConsumerStatusShortMessage.UNSUPPORTED_TYPE,
                    f"Unsupported mime type {mime_type}",
                )
            # 2/3

            # 3.2/3
            if self.metadata.remote_ocr and not getattr(
                parser_class,
                "uses_remote_service",
                False,
            ):
                self.log.warning(
                    "Remote OCR was requested for this document but no remote "
                    "parser is available for it, processing locally instead.",
                )
            # 3.2/3
            # 2/3

            self.run_pre_consume_script()  # 2/4

            # This doesn't parse the document yet, but gives us a parser.
            with parser_class() as document_parser:
                document_parser.configure(
                    ParserContext(mailrule_id=self.input_doc.mailrule_id),
                )

                self.log.debug(
                    f"Parser: {document_parser.name} v{document_parser.version}",
                )

                # Parse the document. This may take some time.

                text = None
                date = None
                thumbnail = None
                archive_path = None  # 3.1/4
                page_count = None  # 3.1/4

                try:
                    self._send_progress(
                        20,
                        100,
                        ProgressStatusOptions.WORKING,
                        ConsumerStatusShortMessage.PARSING_DOCUMENT,
                    )
                    self.log.debug(f"Parsing {self.filename}...")

                    # 3.1/4
                    produce_archive = should_produce_archive(
                        document_parser,
                        mime_type,
                        self.working_copy,
                        self.log,
                    )
                    # 3.1/4
                    document_parser.parse(
                        self.working_copy,
                        mime_type,
                        produce_archive=produce_archive,  # 3.1/4
                    )

                    self.log.debug(f"Generating thumbnail for {self.filename}...")
                    self._send_progress(
                        70,
                        100,
                        ProgressStatusOptions.WORKING,
                        ConsumerStatusShortMessage.GENERATING_THUMBNAIL,
                    )
                    thumbnail = document_parser.get_thumbnail(
                        self.working_copy,
                        mime_type,
                    )

                    text = document_parser.get_text()
                    date = document_parser.get_date()
                    # 3.1/6
                    if date is None:
                        self._send_progress(
                            90,
                            100,
                            ProgressStatusOptions.WORKING,
                            ConsumerStatusShortMessage.PARSE_DATE,
                        )
                        with get_date_parser() as date_parser:
                            date = next(date_parser.parse(self.filename, text), None)
                    # 3.1/6
                    # 3.1/4
                    archive_path = document_parser.get_archive_path()
                    page_count = document_parser.get_page_count(
                        self.working_copy,
                        mime_type,
                    )
                    # 3.1/4

                except ParseError as e:
                    self._fail(
                        str(e),
                        f"Error occurred while consuming document {self.filename}: {e}",
                        exc_info=True,
                        exception=e,
                    )
                except Exception as e:
                    self._fail(
                        str(e),
                        f"Unexpected error while consuming document {self.filename}: {e}",
                        exc_info=True,
                        exception=e,
                    )

                self._send_progress(
                    95,
                    100,
                    ProgressStatusOptions.WORKING,
                    ConsumerStatusShortMessage.SAVE_DOCUMENT,
                )
                # now that everything is done, we can start to store the document
                # in the system. This will be a transaction and reasonably fast.
                try:
                    with transaction.atomic():
                        # store the document.
                        document = self._store(
                            text=text,
                            date=date,
                            page_count=page_count,  # 3.1/4
                            mime_type=mime_type,
                        )

                        # After everything is in the database, copy the files into
                        # place. If this fails, we'll also rollback the transaction.
                        with FileLock(settings.MEDIA_LOCK):
                            generated_filename = generate_unique_filename(document)
                            document.filename = generated_filename
                            create_source_path_directory(document.source_path)

                            self._write(
                                self.unmodified_original
                                if self.unmodified_original is not None
                                else self.working_copy,
                                document.source_path,
                            )

                            self._write(
                                thumbnail,
                                document.thumbnail_path,
                            )

                            # 3.1/4
                            if archive_path and Path(archive_path).is_file():
                                generated_archive_filename = generate_unique_filename(
                                    document,
                                    archive_filename=True,
                                )
                                document.archive_filename = generated_archive_filename
                                create_source_path_directory(document.archive_path)
                                self._write(
                                    archive_path,
                                    document.archive_path,
                                )

                                document.archive_checksum = compute_checksum(
                                    document.archive_path,
                                )
                            # 3.1/4

                        # Don't save with the lock active. Saving will cause the file
                        # renaming logic to acquire the lock as well.
                        # This triggers things like file renaming
                        document.save()

                        # Delete the file only if it was successfully consumed
                        self.log.debug(
                            f"Deleting original file {self.input_doc.original_file}",
                        )
                        self.input_doc.original_file.unlink()
                        self.log.debug(f"Deleting working copy {self.working_copy}")
                        self.working_copy.unlink()
                        if self.unmodified_original is not None:  # pragma: no cover
                            self.log.debug(
                                f"Deleting unmodified original file {self.unmodified_original}",
                            )
                            self.unmodified_original.unlink()

                        # https://github.com/jonaswinkler/paperless-ng/discussions/1037
                        shadow_file = (
                            Path(self.input_doc.original_file).parent
                            / f"._{Path(self.input_doc.original_file).name}"
                        )

                        if Path(shadow_file).is_file():
                            self.log.debug(f"Deleting shadow file {shadow_file}")
                            Path(shadow_file).unlink()

                except Exception as e:
                    self._fail(
                        str(e),
                        f"The following error occurred while storing document "
                        f"{self.filename} after parsing: {e}",
                        exc_info=True,
                        exception=e,
                    )

        self.log.info(f"Document {document} consumption finished")

        self._send_progress(
            100,
            100,
            ProgressStatusOptions.SUCCESS,
            ConsumerStatusShortMessage.FINISHED,
            document.id,
        )

        # Return the most up to date fields
        document.refresh_from_db()

        return ConsumeFileSuccessResult(document_id=document.pk)

    # Создает запись Document: заголовок из имени файла, дата создания
    def _store(
        self,
        text: str,
        date: datetime.datetime | None,
        page_count: int | None,  # 3.1/4
        mime_type: str,
    ) -> Document:
        # If someone gave us the original filename, use it instead of doc.

        self.log.debug("Saving record to database")

        if self.metadata.created is not None:
            create_date = self.metadata.created
            self.log.debug(
                f"Creation date from post_documents parameter: {create_date}",
            )
        elif date is not None:
            create_date = date
            self.log.debug(f"Creation date from parse_date: {create_date}")
        else:
            stats = Path(self.input_doc.original_file).stat()
            create_date = datetime.datetime.fromtimestamp(
                stats.st_mtime,
                tz=timezone.get_current_timezone(),
            )
            self.log.debug(f"Creation date from st_mtime: {create_date}")

        if self.metadata.filename:
            title = Path(self.metadata.filename).stem
        else:
            title = self.input_doc.original_file.stem

        file_for_checksum = (
            self.unmodified_original
            if self.unmodified_original is not None
            else self.working_copy
        )

        document = Document.objects.create(
            title=title[:127],
            content=text,
            mime_type=mime_type,
            checksum=compute_checksum(file_for_checksum),
            created=create_date,
            modified=create_date,
            page_count=page_count,  # 3.1/4
            original_filename=self.filename,
        )

        return document

    # Копирует файл и пытается сохранить время изменения
    def _write(self, source, target) -> None:
        with (
            Path(source).open("rb") as read_file,
            Path(target).open("wb") as write_file,
        ):
            shutil.copyfileobj(read_file, write_file)

        # Attempt to copy file's original stats, but it's ok if we can't
        try:
            copy_basic_file_stats(source, target)
        except Exception:  # pragma: no cover
            pass


# Проверки перед обработкой: файл есть, не дубликат, папки созданы
class ConsumerPreflightPlugin(
    NoCleanupPluginMixin,
    NoSetupPluginMixin,
    AlwaysRunPluginMixin,
    LoggingMixin,
    ConsumerPluginMixin,
    ConsumeTaskPlugin,
):
    NAME: str = "ConsumerPreflightPlugin"
    logging_name = LOGGING_NAME

    def pre_check_file_exists(self) -> None:
        """
        Confirm the input file still exists where it should
        """
        if TYPE_CHECKING:
            assert isinstance(self.input_doc.original_file, Path), (
                self.input_doc.original_file
            )
        if not self.input_doc.original_file.is_file():
            self._fail(
                ConsumerStatusShortMessage.FILE_NOT_FOUND,
                f"Cannot consume {self.input_doc.original_file}: File not found.",
            )

    def pre_check_duplicate(self) -> None:
        """
        Using the SHA256 of the file, check this exact file doesn't already exist
        """
        checksum = compute_checksum(Path(self.input_doc.original_file))
        existing_doc = Document.global_objects.filter(
            Q(checksum=checksum) | Q(archive_checksum=checksum),  # 3.1/4
        )
        if existing_doc.exists():
            existing_doc = existing_doc.order_by("-created")
            duplicates_in_trash = existing_doc.filter(deleted_at__isnull=False)
            log_msg = (
                f"Consuming duplicate {self.filename}: "
                f"{existing_doc.count()} existing document(s) share the same content."
            )

            if duplicates_in_trash.exists():
                log_msg += " Note: at least one existing document is in the trash."

            self.log.warning(log_msg)

            if settings.CONSUMER_DELETE_DUPLICATES:
                duplicate = existing_doc.first()
                duplicate_label = (
                    duplicate.title
                    or duplicate.original_filename
                    or (Path(duplicate.filename).name if duplicate.filename else None)
                    or str(duplicate.pk)
                )

                Path(self.input_doc.original_file).unlink()

                failure_msg = (
                    f"Not consuming {self.filename}: "
                    f"It is a duplicate of {duplicate_label} (#{duplicate.pk})"
                )
                status_msg = ConsumerStatusShortMessage.DOCUMENT_ALREADY_EXISTS

                if duplicates_in_trash.exists():
                    status_msg = (
                        ConsumerStatusShortMessage.DOCUMENT_ALREADY_EXISTS_IN_TRASH
                    )
                    failure_msg += " Note: existing document is in the trash."

                self._send_progress(100, 100, ProgressStatusOptions.FAILED, status_msg)
                self.log.error(failure_msg)
                in_trash = duplicates_in_trash.exists()
                raise ConsumeFileDuplicateError(
                    f"{self.filename}: {failure_msg}",
                    duplicate.pk,
                    in_trash=in_trash,
                )

    def pre_check_directories(self) -> None:
        """
        Ensure all required directories exist before attempting to use them
        """
        settings.SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
        settings.THUMBNAIL_DIR.mkdir(parents=True, exist_ok=True)
        settings.ORIGINALS_DIR.mkdir(parents=True, exist_ok=True)
        settings.ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)  # 3.1/4

    def run(self) -> None:
        self._send_progress(
            0,
            100,
            ProgressStatusOptions.STARTED,
            ConsumerStatusShortMessage.NEW_FILE,
        )

        # Make sure that preconditions for consuming the file are met.

        self.pre_check_file_exists()
        self.pre_check_duplicate()
        self.pre_check_directories()
# 2/3
