# файл 1/6
# 1/6
# пути из переменных и id процесса для имени пробного файла
import os
# права папки в тексте ошибки
import stat
# пути к папкам
from pathlib import Path
# аргументы функций проверки
from typing import Any

# DATA_DIR, MEDIA_ROOT, DEBUG, TIME_ZONE и др.
from django.conf import settings
# результаты проверок: ошибка и предупреждение
from django.core.checks import Error
from django.core.checks import Warning
# регистрация функции как системной проверки Django
from django.core.checks import register

exists_message = "{} is set but doesn't exist."
exists_hint = "Create a directory at {}"
writeable_message = "{} is not writeable"
writeable_hint = (
    "Set the permissions of {} to be writeable by the user running the "
    "Paperless services"
)


# Папка существует и в нее можно писать; вызывается из paths_check
def path_check(var: str, directory: Path) -> list[Error]:
    messages: list[Error] = []
    if directory:
        if not directory.is_dir():
            messages.append(
                Error(exists_message.format(var), exists_hint.format(directory)),
            )
        else:
            test_file: Path = directory / f"__paperless_write_test_{os.getpid()}__"
            try:
                with test_file.open("w"):
                    pass
            except PermissionError:
                dir_stat: os.stat_result = Path(directory).stat()
                dir_mode: str = stat.filemode(dir_stat.st_mode)
                dir_owner: str = ""
                dir_group: str = ""
                messages.append(
                    Error(
                        writeable_message.format(var),
                        writeable_hint.format(
                            f"\n{dir_mode} {dir_owner} {dir_group} {directory}\n",
                        ),
                    ),
                )
            finally:
                try:
                    if test_file.is_file():
                        test_file.unlink()
                except (PermissionError, OSError):
                    # Skip cleanup if we can't access the file — expected in permission tests
                    pass

    return messages


@register()
def paths_check(app_configs: Any, **kwargs: Any) -> list[Error]:
    """
    Check the various paths for existence, readability and writeability
    """

    return (
        path_check("PAPERLESS_DATA_DIR", settings.DATA_DIR)
        + path_check("PAPERLESS_MEDIA_ROOT", settings.MEDIA_ROOT)
        + path_check("PAPERLESS_CONSUMPTION_DIR", settings.CONSUMPTION_DIR)
    )


# Предупреждение при включенном DEBUG
@register()
def debug_mode_check(app_configs: Any, **kwargs: Any) -> list[Warning]:
    if settings.DEBUG:
        return [
            Warning(
                "DEBUG mode is enabled. Disable Debug mode. This is a serious "
                "security issue, since it puts security overrides in place "
                "which are meant to be only used during development. This "
                "also means that paperless will tell anyone various "
                "debugging information when something goes wrong.",
            ),
        ]
    else:
        return []


@register()
def settings_values_check(app_configs: Any, **kwargs: Any) -> list[Error | Warning]:
    """
    Validates at least some of the user provided settings
    """

    def _timezone_validate():
        """
        Validates the user provided timezone is a valid timezone
        """
        # список известных часовых поясов
        import zoneinfo

        msgs = []
        if settings.TIME_ZONE not in zoneinfo.available_timezones():
            msgs.append(
                Error(f'Timezone "{settings.TIME_ZONE}" is not a valid timezone'),
            )
        return msgs

    return (
        _timezone_validate()
    )


# Отличие от оригинала: проверка check_v3_minimum_upgrade_version не переносится - она требует
# сжатые миграции оригинала (0001_squashed), а у копии свои миграции
@register()
def check_deprecated_db_settings(
    app_configs: object,
    **kwargs: object,
) -> list[Warning]:
    """Check for deprecated database environment variables.

    Detects legacy advanced options that should be migrated to
    PAPERLESS_DB_OPTIONS. Returns one Warning per deprecated variable found.
    """
    deprecated_vars = (
        "PAPERLESS_DB_TIMEOUT",
        "PAPERLESS_DB_POOLSIZE",
        "PAPERLESS_DBSSLMODE",
        "PAPERLESS_DBSSLROOTCERT",
        "PAPERLESS_DBSSLCERT",
        "PAPERLESS_DBSSLKEY",
    )

    warnings: list[Warning] = []

    for var_name in deprecated_vars:
        if not os.getenv(var_name):
            continue
        warnings.append(
            Warning(
                f"Deprecated environment variable: {var_name}",
                hint=(
                    f"{var_name} is deprecated. "
                    f"Set the equivalent option via PAPERLESS_DB_OPTIONS instead. "
                    "See https://docs.paperless-ngx.com/migration-v3/ for the full reference."
                ),
                id="paperless.W001",
            ),
        )

    return warnings
# 1/6
