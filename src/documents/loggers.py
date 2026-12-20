# файл 2/3
# 2/3
# журнал с общим group для всех записей одной обработки
import logging
# новый group на каждую обработку
import uuid


# Подмешивается в плагины consumer (documents/consumer.py): self.log пишет с group
class LoggingMixin:
    def renew_logging_group(self) -> None:
        """
        Creates a new UUID to group subsequent log calls together with
        the extra data named group
        """
        self.logging_group = uuid.uuid4()
        self.log = logging.LoggerAdapter(
            logging.getLogger(self.logging_name),
            extra={"group": self.logging_group},
        )
# 2/3
