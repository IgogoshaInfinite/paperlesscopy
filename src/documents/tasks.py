# файл 2/5
# 2/5
# журнал paperless.tasks
import logging
# временная папка задачи
from pathlib import Path
# временная папка для плагинов
from tempfile import TemporaryDirectory

# тип self у задачи с bind=True
from celery import Task
# задача Celery без привязки к приложению
from celery import shared_task
# SCRATCH_DIR
from django.conf import settings

# отказ из-за дубликата (documents/consumer.py)
from documents.consumer import ConsumeFileDuplicateError
# основной плагин (documents/consumer.py)
from documents.consumer import ConsumerPlugin
# плагин проверок (documents/consumer.py)
from documents.consumer import ConsumerPreflightPlugin
# входной документ (documents/data_models.py)
from documents.data_models import ConsumableDocument
# результат при дубликате (documents/data_models.py)
from documents.data_models import ConsumeFileDuplicateResult
# результат при успехе (documents/data_models.py)
from documents.data_models import ConsumeFileSuccessResult
# переопределения (documents/data_models.py)
from documents.data_models import DocumentMetadataOverrides
# тип класса плагина (documents/plugins/base.py)
from documents.plugins.base import ConsumeTaskPlugin
# прогресс через channels (documents/plugins/helpers.py)
from documents.plugins.helpers import ProgressManager
# статус FAILED (documents/plugins/helpers.py)
from documents.plugins.helpers import ProgressStatusOptions
# ID задачи для журнала (paperless/logging.py)
from paperless.logging import consume_task_id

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
