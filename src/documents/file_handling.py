# файл 2/3
# 2/3
# пути к файлам
from pathlib import Path

# ORIGINALS_DIR
from django.conf import settings

# тип документа в generate_filename (documents/models.py)
from documents.models import Document


# Создает папку, в которой будет лежать файл документа
def create_source_path_directory(source_path: Path) -> None:
    source_path.parent.mkdir(parents=True, exist_ok=True)


def generate_unique_filename(doc) -> Path:
    """
    Generates a unique filename for doc in settings.ORIGINALS_DIR.

    The returned filename is guaranteed to be either the current filename
    of the document if unchanged, or a new filename that does not correspondent
    to any existing files. The function will append _01, _02, etc to the
    filename before the extension to avoid conflicts.

    """
    old_filename = Path(doc.filename) if doc.filename else None
    root = settings.ORIGINALS_DIR

    base_filename = generate_filename(doc)

    file_extension = doc.file_type
    filename_stem = base_filename.name.removesuffix(file_extension)
    counter = 0

    while True:
        new_filename = base_filename
        if counter:
            new_filename = base_filename.with_name(
                f"{filename_stem}_{counter:02}{file_extension}",
            )

        if new_filename == old_filename:
            # still the same as before.
            return new_filename

        if (root / new_filename).exists():
            counter += 1
        else:
            return new_filename


# Имя файла документа: номер из 7 цифр и расширение, например 0000001.pdf
def generate_filename(
    doc: Document,
) -> Path:
    filetype_str = doc.file_type

    # No template, use document ID
    final_filename = f"{doc.pk:07}{filetype_str}"
    full_path = Path(final_filename)

    return full_path
# 2/3
