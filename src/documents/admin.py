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
        "original_filename",
    )

    list_display_links = ("title",)

    list_display = ("id", "title", "mime_type", "filename")

    list_filter = (("mime_type"),)

    ordering = ["-id"]

    date_hierarchy = "created"

    # Кнопки "Добавить" нет: документы появляются только через обработку файлов
    def has_add_permission(self, request):
        return False

    # Исправление: метод created_ из оригинала убран - он нигде не используется и упал бы:
    # created теперь DateField, а у даты нет .date()


admin.site.register(Document, DocumentAdmin)
# 1/8
