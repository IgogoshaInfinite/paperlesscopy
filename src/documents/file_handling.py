# файл 2/3
# 2/3
# пути к файлам
from pathlib import Path

# ORIGINALS_DIR и ARCHIVE_DIR
from django.conf import settings

# тип документа в generate_filename (documents/models.py)
from documents.models import Document


# Создает папку, в которой будет лежать файл документа
def create_source_path_directory(source_path: Path) -> None:
    source_path.parent.mkdir(parents=True, exist_ok=True)


def generate_unique_filename(doc, *, archive_filename=False) -> Path:  # 3.1/4
    """
    Generates a unique filename for doc in settings.ORIGINALS_DIR.

    The returned filename is guaranteed to be either the current filename
    of the document if unchanged, or a new filename that does not correspondent
    to any existing files. The function will append _01, _02, etc to the
    filename before the extension to avoid conflicts.

    If archive_filename is True, return a unique archive filename instead.

    """
    # 2/3
    # 3.1/4
    if archive_filename:
        old_filename: Path | None = (
            Path(doc.archive_filename) if doc.archive_filename else None
        )
        root = settings.ARCHIVE_DIR
    else:
        old_filename = Path(doc.filename) if doc.filename else None
        root = settings.ORIGINALS_DIR

    base_filename = generate_filename(doc, archive_filename=archive_filename)

    # If generating archive filenames, try to make a name that is similar to
    # the original filename first.

    if archive_filename and doc.filename:
        # Try to create a simple PDF version based on the original filename
        # but preserve any directory structure from the template
        if str(base_filename.parent) != ".":
            # Has directory structure, preserve it
            simple_pdf_name = base_filename.parent / (Path(doc.filename).stem + ".pdf")
        else:
            # No directory structure
            simple_pdf_name = Path(Path(doc.filename).stem + ".pdf")

        if simple_pdf_name == old_filename or not (root / simple_pdf_name).exists():
            return simple_pdf_name

    file_extension = ".pdf" if archive_filename else doc.file_type
    # 3.1/4
    # 2/3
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
    *,  # 3.1/4
    archive_filename=False,  # 3.1/4
) -> Path:
    filetype_str = ".pdf" if archive_filename else doc.file_type  # 3.1/4

    # No template, use document ID
    final_filename = f"{doc.pk:07}{filetype_str}"
    full_path = Path(final_filename)

    return full_path
# 2/3
