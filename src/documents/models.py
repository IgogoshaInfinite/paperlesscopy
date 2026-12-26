# файл 1/8
# 1/8
# дата по умолчанию для created
import datetime
# пути к файлам документа
from pathlib import Path  # 2/3
# неизменяемые константы класса
from typing import Final

# ORIGINALS_DIR, ARCHIVE_DIR и THUMBNAIL_DIR
from django.conf import settings  # 2/3

# пользователь - владелец объекта
from django.contrib.auth.models import User
# число страниц не меньше 1 (page_count)
from django.core.validators import MinValueValidator  # 3.1/4
# поля и модели
from django.db import models
# текущее время для added
from django.utils import timezone
# перевод строк
from django.utils.translation import gettext_lazy as _
# тип вычисляемого поля content_length
from django.db.models import PositiveIntegerField
# длина строки в базе для content_length
from django.db.models.functions import Length
# мягкое удаление: поля deleted_at, restored_at, transaction_id и менеджеры
from django_softdelete.models import SoftDeleteModel  # 2/3

# расширение файла по MIME-типу (documents/parsers.py)
from documents.parsers import get_default_file_extension  # 2/3


# Абстрактная модель с владельцем; от нее наследуются Document и будущие справочники
class ModelWithOwner(models.Model):
    owner = models.ForeignKey(
        User,
        blank=True,
        null=True,
        default=None,
        on_delete=models.SET_NULL,
        verbose_name=_("owner"),
    )

    class Meta:
        abstract = True


# Документ: текст, файлы на диске и метаданные; админка в documents/admin.py
class Document(SoftDeleteModel, ModelWithOwner):  # type: ignore[django-manager-missing]  # 2/3
    MAX_STORED_FILENAME_LENGTH: Final[int] = 1024

    title = models.CharField(_("title"), max_length=128, blank=True, db_index=True)

    content = models.TextField(
        _("content"),
        blank=True,
        help_text=_(
            "The raw, text-only data of the document. This field is "
            "primarily used for searching.",
        ),
    )

    content_length = models.GeneratedField(
        expression=Length("content"),
        output_field=PositiveIntegerField(default=0),
        db_persist=True,
        null=False,
        serialize=False,
        help_text="Length of the content field in characters. Automatically maintained by the database for faster statistics computation.",
    )

    mime_type = models.CharField(_("mime type"), max_length=256, editable=False)

    checksum = models.CharField(
        _("checksum"),
        max_length=64,
        editable=False,
        db_index=True,
        help_text=_("The checksum of the original document."),
    )
    # 1/8

    # 3.1/4
    archive_checksum = models.CharField(
        _("archive checksum"),
        max_length=64,
        editable=False,
        blank=True,
        null=True,
        db_index=True,
        help_text=_("The checksum of the archived document."),
    )

    page_count = models.PositiveIntegerField(
        _("page count"),
        blank=False,
        null=True,
        unique=False,
        db_index=True,
        validators=[MinValueValidator(1)],
        help_text=_(
            "The number of pages of the document.",
        ),
    )
    # 3.1/4

    # 1/8
    created = models.DateField(
        _("created"),
        default=datetime.date.today,
        db_index=True,
    )

    modified = models.DateTimeField(
        _("modified"),
        auto_now=True,
        editable=False,
        db_index=True,
    )

    added = models.DateTimeField(
        _("added"),
        default=timezone.now,
        editable=False,
        db_index=True,
    )

    filename = models.FilePathField(
        _("filename"),
        max_length=MAX_STORED_FILENAME_LENGTH,
        editable=False,
        default=None,
        unique=True,
        null=True,
        help_text=_("Current filename in storage"),
    )
    # 1/8

    # 3.1/4
    archive_filename = models.FilePathField(
        _("archive filename"),
        max_length=MAX_STORED_FILENAME_LENGTH,
        editable=False,
        default=None,
        unique=True,
        null=True,
        help_text=_("Current archive filename in storage"),
    )
    # 3.1/4

    # 1/8
    original_filename = models.CharField(
        _("original filename"),
        max_length=MAX_STORED_FILENAME_LENGTH,
        editable=False,
        default=None,
        unique=False,
        null=True,
        help_text=_("The original name of the file when it was uploaded"),
    )

    class Meta:
        ordering = ("-created",)
        verbose_name = _("document")
        verbose_name_plural = _("documents")
        indexes = [
            models.Index(fields=["owner", "created"]),
        ]

    # Строка в админке и логах: дата и заголовок
    def __str__(self) -> str:
        created = self.created.isoformat()

        res = f"{created}"

        if self.title:
            res += f" {self.title}"
        return res
    # 1/8

    # 2/3
    # Путь к оригиналу в ORIGINALS_DIR
    @property
    def source_path(self) -> Path:
        fname = str(self.filename) if self.filename else f"{self.pk:07}{self.file_type}"

        return (settings.ORIGINALS_DIR / Path(fname)).resolve()
    # 2/3

    # 3.1/4
    # Есть ли архивная PDF/A
    @property
    def has_archive_version(self) -> bool:
        return self.archive_filename is not None

    # Путь к архиву в ARCHIVE_DIR или None
    @property
    def archive_path(self) -> Path | None:
        if self.has_archive_version:
            return (settings.ARCHIVE_DIR / Path(str(self.archive_filename))).resolve()
        else:
            return None
    # 3.1/4

    # 2/3
    # Расширение по MIME-типу, например .pdf
    @property
    def file_type(self):
        return get_default_file_extension(self.mime_type)

    # Путь к миниатюре в THUMBNAIL_DIR
    @property
    def thumbnail_path(self) -> Path:
        webp_file_name = f"{self.pk:07}.webp"

        webp_file_path = settings.THUMBNAIL_DIR / Path(webp_file_name)

        return webp_file_path.resolve()
    # 2/3
