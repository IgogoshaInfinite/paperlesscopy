# файл 2/3
# 2/3
"""Test sample files shared across tests.

A sample used by a single app stays in that app's ``tests/samples`` tree.
Samples needed by more than one app, or stored under more than one name, live
here exactly once.
"""

# пути к образцам
from pathlib import Path

SHARED_SAMPLES_DIR = (Path(__file__).parent / "sample_files").resolve()

SIMPLE_DIGITAL_PDF = SHARED_SAMPLES_DIR / "simple-digital.pdf"
MULTI_PAGE_DIGITAL_PDF = SHARED_SAMPLES_DIR / "multi-page-digital.pdf"  # 3.1/3
WITH_FORM_PDF = SHARED_SAMPLES_DIR / "with-form.pdf"  # 3.1/3
MULTI_PAGE_IMAGES_PDF = SHARED_SAMPLES_DIR / "multi-page-images.pdf"
# 2/3
