# файл 2/3
# 2/3
# тип генератора в контекстном менеджере
from collections.abc import Generator
# get_consumer как контекстный менеджер
from contextlib import contextmanager
# путь к файлу
from pathlib import Path

# основной плагин (documents/consumer.py)
from documents.consumer import ConsumerPlugin
# плагин проверок (documents/consumer.py)
from documents.consumer import ConsumerPreflightPlugin
# входной документ (documents/data_models.py)
from documents.data_models import ConsumableDocument
# переопределения (documents/data_models.py)
from documents.data_models import DocumentMetadataOverrides
# источник документа (documents/data_models.py)
from documents.data_models import DocumentSource
# прогресс без Redis (paperless_testing/fakes/progress.py)
from paperless_testing.fakes.progress import FakeProgressManager


# Отличие от оригинала: без AsnCheckPlugin - он появится на этапе 15 (штрихкоды и ASN)
class GetConsumerMixin:
    @contextmanager
    def get_consumer(
        self,
        filepath: Path,
        overrides: DocumentMetadataOverrides | None = None,
        source: DocumentSource = DocumentSource.ConsumeFolder,
        mailrule_id: int | None = None,
    ) -> Generator[ConsumerPlugin, None, None]:
        # Store this for verification
        self.status = FakeProgressManager(filepath.name, None)
        doc = ConsumableDocument(
            source,
            original_file=filepath,
            mailrule_id=mailrule_id or None,
        )
        preflight_plugin = ConsumerPreflightPlugin(
            doc,
            overrides or DocumentMetadataOverrides(),
            self.status,  # type: ignore
            self.dirs.scratch_dir,
            "task-id",
        )
        preflight_plugin.setup()
        reader = ConsumerPlugin(
            doc,
            overrides or DocumentMetadataOverrides(),
            self.status,  # type: ignore
            self.dirs.scratch_dir,
            "task-id",
        )
        reader.setup()
        try:
            preflight_plugin.run()
            yield reader
        finally:
            reader.cleanup()
# 2/3
