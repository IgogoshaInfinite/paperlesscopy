# файл 1/7
# 1/7
"""The Paperless-ngx temp directory layout, stated once.

``build_paperless_dirs`` owns where things go and creates them.
``dirs_settings`` owns the mapping onto Django setting names and is pure.
Everything else in the test suite is a caller of these two.
"""

# аннотации типов не вычисляются при загрузке модуля
from __future__ import annotations

# неизменяемый набор путей
from dataclasses import dataclass
# пути к папкам
from pathlib import Path
# словарь с заданными ключами и типами
from typing import TypedDict

# автофикстура в DirectoriesMixin
import pytest  # 2/3


@dataclass(frozen=True, slots=True)
class PaperlessDirs:
    """Standard Paperless-ngx directory layout for tests."""

    data_dir: Path
    scratch_dir: Path
    media_dir: Path
    consumption_dir: Path
    static_dir: Path
    originals_dir: Path
    thumbnail_dir: Path
    archive_dir: Path
    media_lock: Path  # 2/3


class DirSettings(TypedDict):
    """The Django settings the layout above maps onto."""

    DATA_DIR: Path
    SCRATCH_DIR: Path
    MEDIA_ROOT: Path
    ORIGINALS_DIR: Path
    THUMBNAIL_DIR: Path
    ARCHIVE_DIR: Path
    CONSUMPTION_DIR: Path
    STATIC_ROOT: Path
    MEDIA_LOCK: Path  # 2/3


def build_paperless_dirs(root: Path) -> PaperlessDirs:
    """Compute the layout under root and create the directories."""
    data_dir = root / "data"
    media_dir = root / "media"
    documents_dir = media_dir / "documents"

    dirs = PaperlessDirs(
        data_dir=data_dir,
        scratch_dir=root / "scratch",
        media_dir=media_dir,
        consumption_dir=root / "consume",
        static_dir=root / "static",
        originals_dir=documents_dir / "originals",
        thumbnail_dir=documents_dir / "thumbnails",
        archive_dir=documents_dir / "archive",
        media_lock=media_dir / "media.lock",  # 2/3
    )

    for directory in (
        dirs.data_dir,
        dirs.scratch_dir,
        dirs.media_dir,
        dirs.consumption_dir,
        dirs.static_dir,
        dirs.originals_dir,
        dirs.thumbnail_dir,
        dirs.archive_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)

    return dirs


def dirs_settings(dirs: PaperlessDirs) -> DirSettings:
    """Map the layout onto Django setting names."""
    return DirSettings(
        DATA_DIR=dirs.data_dir,
        SCRATCH_DIR=dirs.scratch_dir,
        MEDIA_ROOT=dirs.media_dir,
        ORIGINALS_DIR=dirs.originals_dir,
        THUMBNAIL_DIR=dirs.thumbnail_dir,
        ARCHIVE_DIR=dirs.archive_dir,
        CONSUMPTION_DIR=dirs.consumption_dir,
        STATIC_ROOT=dirs.static_dir,
        MEDIA_LOCK=dirs.media_lock,  # 2/3
    )
# 1/7


# 2/3
class DirectoriesMixin:
    """Bridges the directory fixture to unittest TestCase subclasses and to
    plain pytest test classes that want `self.dirs`.

    Delete once no class depends on it.
    """

    dirs: PaperlessDirs

    @pytest.fixture(autouse=True)
    def _paperless_dirs(self, paperless_dirs: PaperlessDirs) -> None:
        self.dirs = paperless_dirs
# 2/3
