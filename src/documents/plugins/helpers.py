# файл 2/3
# 2/3
# статусы прогресса
import enum
# импорты ниже только для проверки типов
from typing import TYPE_CHECKING
# точное значение поля type
from typing import Literal
# тип возврата __enter__
from typing import Self
# псевдоним типа сообщения
from typing import TypeAlias
# словари с заданными ключами
from typing import TypedDict

# вызов асинхронных методов канала из синхронного кода
from asgiref.sync import async_to_sync
# канал из настройки CHANNEL_LAYERS
from channels.layers import get_channel_layer

if TYPE_CHECKING:
    # тип канала Redis
    from channels_redis.pubsub import RedisPubSubChannelLayer


# Статус обработки в сообщении прогресса
class ProgressStatusOptions(enum.StrEnum):
    STARTED = "STARTED"
    WORKING = "WORKING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"


# Данные одного сообщения прогресса
class ProgressUpdateData(TypedDict):
    filename: str | None
    task_id: str | None
    current_progress: int
    max_progress: int
    status: str
    message: str
    document_id: int | None
    owner_id: int | None
    users_can_view: list[int]
    groups_can_view: list[int]


# Сообщение прогресса для группы status_updates
class StatusUpdatePayload(TypedDict):
    type: Literal["status_update"]
    data: ProgressUpdateData


# Все виды сообщений; остальные виды добавятся на этапе 8
WebsocketPayload: TypeAlias = StatusUpdatePayload


class BaseStatusManager:
    """
    Handles sending of progress information via the channel layer, with proper management
    of the open/close of the layer to ensure messages go out and everything is cleaned up
    """

    def __init__(self) -> None:
        self._channel: RedisPubSubChannelLayer | None = None

    def __enter__(self) -> Self:
        self.open()
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        self.close()

    def open(self) -> None:
        """
        If not already opened, gets the default channel layer
        opened and ready to send messages
        """
        if self._channel is None:
            self._channel = get_channel_layer()

    def close(self) -> None:
        """
        If it was opened, flushes the channel layer
        """
        if self._channel is not None:
            async_to_sync(self._channel.flush)
            self._channel = None

    # Отправка сообщения в группу status_updates
    def send(self, payload: WebsocketPayload) -> None:
        # Ensure the layer is open
        self.open()

        # Just for IDEs
        if TYPE_CHECKING:
            assert self._channel is not None

        # Construct and send the update
        async_to_sync(self._channel.group_send)("status_updates", payload)


# Прогресс обработки одного файла; создается задачей consume_file, передается плагинам
class ProgressManager(BaseStatusManager):
    def __init__(self, filename: str | None = None, task_id: str | None = None) -> None:
        super().__init__()
        self.filename = filename
        self.task_id = task_id

    # Собирает и отправляет сообщение прогресса
    def send_progress(
        self,
        status: ProgressStatusOptions,
        message: str,
        current_progress: int,
        max_progress: int,
        *,
        document_id: int | None = None,
        owner_id: int | None = None,
        users_can_view: list[int] | None = None,
        groups_can_view: list[int] | None = None,
    ) -> None:
        data: ProgressUpdateData = {
            "filename": self.filename,
            "task_id": self.task_id,
            "current_progress": current_progress,
            "max_progress": max_progress,
            "status": status,
            "message": message,
            "document_id": document_id,
            "owner_id": owner_id,
            "users_can_view": users_can_view or [],
            "groups_can_view": groups_can_view or [],
        }
        payload: StatusUpdatePayload = {"type": "status_update", "data": data}
        self.send(payload)
# 2/3
