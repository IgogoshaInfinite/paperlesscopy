# файл 2/3
# 2/3
# SHA-256 файла
import hashlib
# журнал вывода процесса
import logging  # 2/4
# копирование файла
import shutil
# время доступа и изменения файла
from os import utime
# пути к файлам
from pathlib import Path
# тип результата run_subprocess
from subprocess import CompletedProcess  # 2/4
# запуск процесса
from subprocess import run  # 2/4
# аргументы сохранения картинки (remove_alpha_channel)
from typing import Any  # 3.1/3

# MAX_IMAGE_PIXELS (maybe_override_pixel_limit)
from django.conf import settings  # 3.1/3
# чтение и запись картинок
from PIL import Image  # 3.1/3
# кадры многостраничного TIFF
from PIL import ImageSequence  # 3.1/3


# Оба пути в абсолютные Path
def _coerce_to_path(
    source: Path | str,
    dest: Path | str,
) -> tuple[Path, Path]:
    return Path(source).resolve(), Path(dest).resolve()


def copy_basic_file_stats(source: Path | str, dest: Path | str) -> None:
    """
    Copies only the m_time and a_time attributes from source to destination.
    Both are expected to exist.

    The extended attribute copy does weird things with SELinux and files
    copied from temporary directories and copystat doesn't allow disabling
    these copies.

    If there is a PermissionError, skip copying file stats.
    """
    source, dest = _coerce_to_path(source, dest)
    src_stat = source.stat()

    try:
        utime(dest, ns=(src_stat.st_atime_ns, src_stat.st_mtime_ns))
    except PermissionError:
        pass


def copy_file_with_basic_stats(
    source: Path | str,
    dest: Path | str,
) -> None:
    """
    A sort of simpler copy2 that doesn't copy extended file attributes,
    only the access time and modified times from source to dest.

    The extended attribute copy does weird things with SELinux and files
    copied from temporary directories.

    If there is a PermissionError (e.g., on ZFS with acltype=nfsv4)
    fall back to copyfile (data only).
    """
    source, dest = _coerce_to_path(source, dest)

    try:
        shutil.copy(source, dest)
    except PermissionError:
        shutil.copyfile(source, dest)

    copy_basic_file_stats(source, dest)
# 2/3


# 3.1/3
def maybe_override_pixel_limit() -> None:
    """
    Maybe overrides the PIL limit on pixel count, if configured to allow it
    """
    limit: float | int | None = settings.MAX_IMAGE_PIXELS
    if limit is not None and limit >= 0:
        pixel_count = limit
        if pixel_count == 0:
            pixel_count = None
        Image.MAX_IMAGE_PIXELS = pixel_count


def remove_alpha_channel(source: Path, dest: Path) -> Path:
    """
    Writes a copy of the image with its alpha channel dropped, keeping the
    format, every frame, the DPI and any ICC profile.

    The channel is dropped, not composited, so transparent pixels keep their
    underlying color. Returns dest.
    """
    with Image.open(source) as im:
        image_format = im.format
        opaque_mode = "L" if im.mode == "LA" else "RGB"
        frames = [frame.convert(opaque_mode) for frame in ImageSequence.Iterator(im)]
        save_kwargs: dict[str, Any] = {}
        if "dpi" in im.info:
            save_kwargs["dpi"] = im.info["dpi"]
        if "icc_profile" in im.info:
            save_kwargs["icc_profile"] = im.info["icc_profile"]
        if image_format == "WEBP":
            save_kwargs["lossless"] = True
        if len(frames) > 1:
            save_kwargs["save_all"] = True
            save_kwargs["append_images"] = frames[1:]
    frames[0].save(dest, format=image_format, **save_kwargs)
    return dest
# 3.1/3


# 2/3
# 2/4
def run_subprocess(
    arguments: list[str],
    env: dict[str, str] | None = None,
    logger: logging.Logger | None = None,
    *,
    check_exit_code: bool = True,
    log_stdout: bool = True,
    log_stderr: bool = True,
) -> CompletedProcess:
    """
    Runs a subprocess and logs its output, checking return code if requested
    """

    proc_name = arguments[0]

    completed_proc = run(args=arguments, env=env, capture_output=True, check=False)

    if logger:
        logger.info(f"{proc_name} exited {completed_proc.returncode}")

    if log_stdout and logger and completed_proc.stdout:
        stdout_str = (
            completed_proc.stdout.decode("utf8", errors="ignore")
            .strip()
            .split(
                "\n",
            )
        )
        logger.info(f"{proc_name} stdout:")
        for line in stdout_str:
            logger.info(line)

    if log_stderr and logger and completed_proc.stderr:
        stderr_str = (
            completed_proc.stderr.decode("utf8", errors="ignore")
            .strip()
            .split(
                "\n",
            )
        )
        logger.info(f"{proc_name} stderr:")
        for line in stderr_str:
            logger.warning(line)

    # Last, if requested, after logging outputs
    if check_exit_code:
        completed_proc.check_returncode()

    return completed_proc
# 2/4


def compute_checksum(path: Path, chunk_size: int = 65536) -> str:
    """
    Compute the SHA-256 checksum of a file.

    Reads the file in chunks to avoid loading the entire file into memory.

    Args:
        path (Path): Path to the file to hash.
        chunk_size (int, optional): Number of bytes to read per chunk.
            Defaults to 65536.

    Returns:
        str: Hexadecimal SHA-256 digest of the file contents.

    Raises:
        FileNotFoundError: If the file does not exist.
        OSError: If the file cannot be read.
    """
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()
# 2/3
