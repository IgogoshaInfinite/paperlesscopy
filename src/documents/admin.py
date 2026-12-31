# файл 1/8
# 1/8
# админка Django
from django.contrib import admin
# админка с правами на отдельные объекты (django-guardian)
from guardian.admin import GuardedModelAdmin  # 4/1
# админка для дерева тегов (django-treenode)
from treenode.admin import TreeNodeModelAdmin  # 4/1

# корреспондент (documents/models.py)
from documents.models import Correspondent  # 4/1
# модель документа (documents/models.py)
from documents.models import Document
# тип документа (documents/models.py)
from documents.models import DocumentType  # 4/1
# путь хранения (documents/models.py)
from documents.models import StoragePath  # 4/1
# тег (documents/models.py)
from documents.models import Tag  # 4/1
# 1/8


# 4/1
# Корреспонденты в админке; правило сопоставления меняется прямо в списке
class CorrespondentAdmin(GuardedModelAdmin):
    list_display = ("name", "match", "matching_algorithm")
    list_filter = ("matching_algorithm",)
    list_editable = ("match", "matching_algorithm")


# Теги в админке: дерево (TreeNodeModelAdmin) и права на объект
class TagAdmin(GuardedModelAdmin, TreeNodeModelAdmin):
    list_display = ("name", "color", "match", "matching_algorithm")
    list_filter = ("matching_algorithm",)
    list_editable = ("color", "match", "matching_algorithm")
    search_fields = ("color", "name")


# Типы документов в админке
class DocumentTypeAdmin(GuardedModelAdmin):
    list_display = ("name", "match", "matching_algorithm")
    list_filter = ("matching_algorithm",)
    list_editable = ("match", "matching_algorithm")
# 4/1


# 1/8
# Документы в админке: только просмотр и правка; создаются они не здесь (has_add_permission)
class DocumentAdmin(GuardedModelAdmin):  # 4/1
    search_fields = ("correspondent__name", "title", "content", "tags__name")  # 4/1
    readonly_fields = (
        "added",
        "modified",
        "mime_type",
        "filename",
        "checksum",
        "archive_filename",  # 3.1/4
        "archive_checksum",  # 3.1/4
        "original_filename",
        "deleted_at",  # 2/3
    )

    list_display_links = ("title",)

    list_display = ("id", "title", "mime_type", "filename", "archive_filename")  # 3.1/4

    # 3.1/4
    list_filter = (
        ("mime_type"),
        ("archive_filename", admin.EmptyFieldListFilter),
    )
    # 3.1/4

    filter_horizontal = ("tags",)  # 4/1

    ordering = ["-id"]

    date_hierarchy = "created"

    # Кнопки "Добавить" нет: документы появляются только через обработку файлов
    def has_add_permission(self, request):
        return False

    # Исправление: метод created_ из оригинала убран - он нигде не используется и упал бы:
    # created теперь DateField, а у даты нет .date()
    # 1/8

    # 2/3
    def get_queryset(self, request):  # pragma: no cover
        """
        Include trashed documents
        """
        return Document.global_objects.all()
    # 2/3


# 4/1
# Пути хранения в админке
class StoragePathAdmin(GuardedModelAdmin):
    list_display = ("name", "path", "match", "matching_algorithm")
    list_filter = ("path", "matching_algorithm")
    list_editable = ("path", "match", "matching_algorithm")
# 4/1


# 1/8
admin.site.register(Correspondent, CorrespondentAdmin)  # 4/1
admin.site.register(Tag, TagAdmin)  # 4/1
admin.site.register(DocumentType, DocumentTypeAdmin)  # 4/1
admin.site.register(Document, DocumentAdmin)
# 1/8
admin.site.register(StoragePath, StoragePathAdmin)  # 4/1
