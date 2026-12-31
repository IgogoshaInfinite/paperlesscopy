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
# ошибка проверки в Tag.clean (форма админки)
from django.core.exceptions import ValidationError  # 4/1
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
# дерево тегов: поле tn_parent, get_parent, get_ancestors_pks (django-treenode)
from treenode.models import TreeNodeModel  # 4/1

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
# 1/8


# 4/1
# Основа справочников: имя, правило сопоставления (documents/matching.py, этап 4/3) и владелец
class MatchingModel(ModelWithOwner):
    MATCH_NONE = 0
    MATCH_ANY = 1
    MATCH_ALL = 2
    MATCH_LITERAL = 3
    MATCH_REGEX = 4
    MATCH_FUZZY = 5
    MATCH_AUTO = 6

    MATCHING_ALGORITHMS = (
        (MATCH_NONE, _("None")),
        (MATCH_ANY, _("Any word")),
        (MATCH_ALL, _("All words")),
        (MATCH_LITERAL, _("Exact match")),
        (MATCH_REGEX, _("Regular expression")),
        (MATCH_FUZZY, _("Fuzzy word")),
        (MATCH_AUTO, _("Automatic")),
    )

    name = models.CharField(_("name"), max_length=128)

    match = models.CharField(_("match"), max_length=256, blank=True)

    matching_algorithm = models.PositiveSmallIntegerField(
        _("matching algorithm"),
        choices=MATCHING_ALGORITHMS,
        default=MATCH_ANY,
    )

    is_insensitive = models.BooleanField(_("is insensitive"), default=True)

    class Meta(ModelWithOwner.Meta):
        abstract = True
        ordering = ("name",)
        constraints = [
            models.UniqueConstraint(
                fields=["name", "owner"],
                name="%(app_label)s_%(class)s_unique_name_owner",
            ),
            models.UniqueConstraint(
                name="%(app_label)s_%(class)s_name_uniq",
                fields=["name"],
                condition=models.Q(owner__isnull=True),
            ),
        ]

    # Имя в админке и в журнале
    def __str__(self):
        return self.name


# Корреспондент - от кого документ; Document.correspondent
class Correspondent(MatchingModel):
    class Meta(MatchingModel.Meta):
        verbose_name = _("correspondent")
        verbose_name_plural = _("correspondents")


# Тег с иерархией (TreeNodeModel); Document.tags, теги входящих (is_inbox_tag)
class Tag(MatchingModel, TreeNodeModel):
    color = models.CharField(_("color"), max_length=7, default="#a6cee3")
    # Maximum allowed nesting depth for tags (root = 1, max depth = 5)
    MAX_NESTING_DEPTH: Final[int] = 5

    is_inbox_tag = models.BooleanField(
        _("is inbox tag"),
        default=False,
        help_text=_(
            "Marks this tag as an inbox tag: All newly consumed "
            "documents will be tagged with inbox tags.",
        ),
    )

    class Meta(MatchingModel.Meta, TreeNodeModel.Meta):
        verbose_name = _("tag")
        verbose_name_plural = _("tags")

    # Проверка родителя при сохранении формы (админка, API на этапе 7.1)
    def clean(self) -> None:
        # Prevent self-parenting and assigning a descendant as parent
        parent = self.get_parent()
        if parent == self:
            raise ValidationError({"parent": _("Cannot set itself as parent.")})
        if parent and self.pk is not None and self.is_ancestor_of(parent):
            raise ValidationError({"parent": _("Cannot set parent to a descendant.")})

        # Enforce maximum nesting depth
        new_parent_depth = 0
        if parent:
            new_parent_depth = parent.get_ancestors_count() + 1

        height = 0 if self.pk is None else self.get_depth()
        deepest_new_depth = (new_parent_depth + 1) + height
        if deepest_new_depth > self.MAX_NESTING_DEPTH:
            raise ValidationError({"parent": _("Maximum nesting depth exceeded.")})

        return super().clean()


# Тип документа; Document.document_type
class DocumentType(MatchingModel):
    class Meta(MatchingModel.Meta):
        verbose_name = _("document type")
        verbose_name_plural = _("document types")


# Путь хранения; Document.storage_path, шаблон path - этап 5
class StoragePath(MatchingModel):
    path = models.TextField(
        _("path"),
    )

    class Meta(MatchingModel.Meta):
        verbose_name = _("storage path")
        verbose_name_plural = _("storage paths")
# 4/1


# 1/8
# Документ: текст, файлы на диске и метаданные; админка в documents/admin.py
class Document(SoftDeleteModel, ModelWithOwner):  # type: ignore[django-manager-missing]  # 2/3
    MAX_STORED_FILENAME_LENGTH: Final[int] = 1024
    # 1/8

    # 4/1
    correspondent = models.ForeignKey(
        Correspondent,
        blank=True,
        null=True,
        related_name="documents",
        on_delete=models.SET_NULL,
        verbose_name=_("correspondent"),
    )

    storage_path = models.ForeignKey(
        StoragePath,
        blank=True,
        null=True,
        related_name="documents",
        on_delete=models.SET_NULL,
        verbose_name=_("storage path"),
    )
    # 4/1

    # 1/8
    title = models.CharField(_("title"), max_length=128, blank=True, db_index=True)
    # 1/8

    # 4/1
    document_type = models.ForeignKey(
        DocumentType,
        blank=True,
        null=True,
        related_name="documents",
        on_delete=models.SET_NULL,
        verbose_name=_("document type"),
    )
    # 4/1

    # 1/8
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
    # 1/8

    # 4/1
    tags = models.ManyToManyField(
        Tag,
        related_name="documents",
        blank=True,
        verbose_name=_("tags"),
    )
    # 4/1

    # 1/8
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

    # Строка в админке и логах: дата, корреспондент и заголовок
    def __str__(self) -> str:
        created = self.created.isoformat()

        res = f"{created}"

        if self.correspondent:  # 4/1
            res += f" {self.correspondent}"  # 4/1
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

    # 4/1
    # Добавляет теги вместе со всеми их предками; consumer (этап 4/4), обработчики сигналов (этап 4/3)
    def add_nested_tags(self, tags) -> None:
        tag_ids = set()
        for tag in tags:
            tag_ids.add(tag.id)
            tag_ids.update(tag.get_ancestors_pks())

        tags_to_add = self.tags.model.objects.filter(id__in=tag_ids)
        self.tags.add(*tags_to_add)
    # 4/1
