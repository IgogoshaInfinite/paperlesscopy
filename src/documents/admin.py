# файл 1/8
# 1/8
# админка Django
from django.contrib import admin

# модель документа (documents/models.py)
from documents.models import Document


# Документы в админке: только просмотр и правка; создаются они не здесь (has_add_permission)
class DocumentAdmin(admin.ModelAdmin):
    search_fields = ("title", "content")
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


# 1/8
admin.site.register(Document, DocumentAdmin)
# 1/8
