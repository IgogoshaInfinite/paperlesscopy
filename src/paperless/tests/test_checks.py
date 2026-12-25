# файл 1/7
# 1/7
# подмена os.environ
import os
# настоящий shutil.which для подмены в test_binaries_fail_poppler
import shutil  # 3.1/1
# пути в настройках
from pathlib import Path

# параметризация, фикстуры, пропуск теста
import pytest
# уровень сообщения проверки (TestTesseractChecks)
from django.core.checks import ERROR  # 3.1/1
# тип результата проверки
from django.core.checks import Warning
# тип фикстуры settings (pytest-django)
from pytest_django.fixtures import Settings
# тип фикстуры mocker (pytest-mock)
from pytest_mock import MockerFixture

# тестируемые проверки (paperless/checks.py)
from paperless.checks import binaries_check  # 3.1/1
from paperless.checks import check_default_language_available  # 3.1/1
from paperless.checks import check_deprecated_db_settings
from paperless.checks import debug_mode_check
from paperless.checks import paths_check
from paperless.checks import settings_values_check
# набор временных папок (paperless_testing/dirs.py)
from paperless_testing.dirs import PaperlessDirs


# Тесты проверок папок и DEBUG
class TestChecks:
    # 1/7
    # 3.1/1
    # Все бинарники на месте - предупреждений нет
    def test_binaries(self) -> None:
        assert binaries_check(None) == []

    # Ни одного бинарника - по предупреждению на каждый
    def test_binaries_fail(self, mocker: MockerFixture) -> None:
        """
        GIVEN:
            - None of tesseract, ghostscript, pdftoppm or pdfinfo can be found
        WHEN:
            - The binaries check runs
        THEN:
            - One warning is raised per missing binary
        """
        mocker.patch("paperless.checks.shutil.which", return_value=None)
        assert len(binaries_check(None)) == 4

    # Нет одного бинарника poppler - одно предупреждение с его именем
    @pytest.mark.parametrize("binary", ["pdftoppm", "pdfinfo"])
    def test_binaries_fail_poppler(self, mocker: MockerFixture, binary: str) -> None:
        real_which = shutil.which
        mocker.patch(
            "paperless.checks.shutil.which",
            side_effect=lambda name: None if name == binary else real_which(name),
        )

        msgs = binaries_check(None)

        assert len(msgs) == 1
        assert binary in msgs[0].msg

    # 3.1/1
    # 1/7

    # Все папки на месте - ошибок нет
    @pytest.mark.usefixtures("paperless_dirs")
    def test_paths_check(self) -> None:
        assert paths_check(None) == []

    # Несуществующие папки - по ошибке на каждую
    def test_paths_check_dont_exist(self, settings: Settings) -> None:
        settings.MEDIA_ROOT = Path("uuh")
        settings.DATA_DIR = Path("whatever")
        settings.CONSUMPTION_DIR = Path("idontcare")

        msgs = paths_check(None)

        assert len(msgs) == 3, str(msgs)
        for msg in msgs:
            assert msg.msg.endswith("is set but doesn't exist.")

    # Папки без прав на запись - по ошибке на каждую
    # Отличие от оригинала: под root тест пропускается - root пишет в папку даже с правами 000,
    # а наш образ для разработки работает от root
    @pytest.mark.skipif(os.geteuid() == 0, reason="root ignores directory permissions")
    def test_paths_check_no_access(self, paperless_dirs: PaperlessDirs) -> None:
        paperless_dirs.data_dir.chmod(0o000)
        paperless_dirs.media_dir.chmod(0o000)
        paperless_dirs.consumption_dir.chmod(0o000)

        try:
            msgs = paths_check(None)
        finally:
            paperless_dirs.data_dir.chmod(0o777)
            paperless_dirs.media_dir.chmod(0o777)
            paperless_dirs.consumption_dir.chmod(0o777)

        assert len(msgs) == 3
        for msg in msgs:
            assert msg.msg.endswith("is not writeable")

    # DEBUG выключен - предупреждения нет
    def test_debug_disabled(self, settings: Settings) -> None:
        settings.DEBUG = False
        assert debug_mode_check(None) == []

    # DEBUG включен - одно предупреждение
    def test_debug_enabled(self, settings: Settings) -> None:
        settings.DEBUG = True
        assert len(debug_mode_check(None)) == 1


# Тесты settings_values_check с настройками по умолчанию
class TestSettingsChecksAgainstDefaults:
    def test_all_valid(self) -> None:
        """
        GIVEN:
            - Default settings
        WHEN:
            - Settings are validated
        THEN:
            - No system check errors reported
        """
        msgs = settings_values_check(None)
        assert len(msgs) == 0
# 1/7


# 3.1/3
# Неверное значение настройки OCR - ровно одна ошибка
class TestOcrSettingsChecks:
    @pytest.mark.parametrize(
        ("setting", "value", "expected_msg"),
        [
            pytest.param(
                "OCR_OUTPUT_TYPE",
                "notapdf",
                'OCR output type "notapdf"',
                id="invalid-output-type",
            ),
            pytest.param(
                "OCR_MODE",
                "makeitso",
                'OCR output mode "makeitso"',
                id="invalid-mode",
            ),
            pytest.param(
                "OCR_MODE",
                "skip_noarchive",
                'OCR output mode "skip_noarchive"',
                id="deprecated-mode-now-invalid",
            ),
            pytest.param(
                "ARCHIVE_FILE_GENERATION",
                "invalid",
                'PAPERLESS_ARCHIVE_FILE_GENERATION setting "invalid"',
                id="invalid-skip-archive-file",
            ),
            pytest.param(
                "OCR_CLEAN",
                "cleanme",
                'OCR clean mode "cleanme"',
                id="invalid-clean",
            ),
        ],
    )
    def test_invalid_setting_produces_one_error(
        self,
        settings: Settings,
        setting: str,
        value: str,
        expected_msg: str,
    ) -> None:
        """
        GIVEN:
            - Default settings
            - One OCR setting is set to an invalid value
        WHEN:
            - Settings are validated
        THEN:
            - Exactly one system check error is reported containing the expected message
        """
        setattr(settings, setting, value)

        msgs = settings_values_check(None)

        assert len(msgs) == 1
        assert expected_msg in msgs[0].msg
# 3.1/3


# 1/7
# Тесты проверки часового пояса
class TestTimezoneSettingsChecks:
    def test_invalid_timezone(self, settings: Settings) -> None:
        """
        GIVEN:
            - Default settings
            - Timezone is invalid
        WHEN:
            - Settings are validated
        THEN:
            - system check error reported for timezone
        """
        settings.TIME_ZONE = "TheMoon\\MyCrater"

        msgs = settings_values_check(None)

        assert len(msgs) == 1
        assert 'Timezone "TheMoon\\MyCrater"' in msgs[0].msg


DEPRECATED_VARS = (
    "PAPERLESS_DB_TIMEOUT",
    "PAPERLESS_DB_POOLSIZE",
    "PAPERLESS_DBSSLMODE",
    "PAPERLESS_DBSSLROOTCERT",
    "PAPERLESS_DBSSLCERT",
    "PAPERLESS_DBSSLKEY",
)


class TestDeprecatedDbSettings:
    """Test suite for the check_deprecated_db_settings system check."""

    def test_no_deprecated_vars_returns_empty(
        self,
        mocker: MockerFixture,
    ) -> None:
        """No warnings when none of the deprecated vars are present."""
        # clear=True ensures vars from the outer test environment do not leak in
        mocker.patch.dict(os.environ, {}, clear=True)
        result = check_deprecated_db_settings(None)
        assert result == []

    @pytest.mark.parametrize("env_var", DEPRECATED_VARS)
    def test_single_deprecated_var_produces_one_warning(
        self,
        mocker: MockerFixture,
        env_var: str,
    ) -> None:
        """Each deprecated var in isolation produces exactly one warning."""
        mocker.patch.dict(os.environ, {env_var: "some_value"}, clear=True)
        result = check_deprecated_db_settings(None)

        assert len(result) == 1
        warning = result[0]
        assert isinstance(warning, Warning)
        assert warning.id == "paperless.W001"
        assert env_var in warning.hint
        assert "PAPERLESS_DB_OPTIONS" in warning.hint
        assert "https://docs.paperless-ngx.com/migration-v3/" in warning.hint

    def test_multiple_deprecated_vars_produce_one_warning_each(
        self,
        mocker: MockerFixture,
    ) -> None:
        """Each deprecated var present in the environment gets its own warning."""
        set_vars = {
            "PAPERLESS_DB_TIMEOUT": "30",
            "PAPERLESS_DB_POOLSIZE": "10",
            "PAPERLESS_DBSSLMODE": "require",
        }
        mocker.patch.dict(os.environ, set_vars, clear=True)
        result = check_deprecated_db_settings(None)

        assert len(result) == len(set_vars)
        assert all(isinstance(w, Warning) for w in result)
        assert all(w.id == "paperless.W001" for w in result)
        all_hints = " ".join(w.hint for w in result)
        for var_name in set_vars:
            assert var_name in all_hints

    def test_all_deprecated_vars_produces_one_warning_each(
        self,
        mocker: MockerFixture,
    ) -> None:
        """All deprecated vars set simultaneously produces one warning per var."""
        all_vars = dict.fromkeys(DEPRECATED_VARS, "some_value")
        mocker.patch.dict(os.environ, all_vars, clear=True)
        result = check_deprecated_db_settings(None)

        assert len(result) == len(DEPRECATED_VARS)
        assert all(isinstance(w, Warning) for w in result)
        assert all(w.id == "paperless.W001" for w in result)

    def test_unset_vars_not_mentioned_in_warnings(
        self,
        mocker: MockerFixture,
    ) -> None:
        """Vars absent from the environment do not appear in any warning."""
        mocker.patch.dict(
            os.environ,
            {"PAPERLESS_DB_TIMEOUT": "30"},
            clear=True,
        )
        result = check_deprecated_db_settings(None)

        assert len(result) == 1
        assert "PAPERLESS_DB_TIMEOUT" in result[0].hint
        unset_vars = [v for v in DEPRECATED_VARS if v != "PAPERLESS_DB_TIMEOUT"]
        for var_name in unset_vars:
            assert var_name not in result[0].hint

    def test_empty_string_var_not_treated_as_set(
        self,
        mocker: MockerFixture,
    ) -> None:
        """A var set to an empty string is not flagged as a deprecated setting."""
        mocker.patch.dict(
            os.environ,
            {"PAPERLESS_DB_TIMEOUT": ""},
            clear=True,
        )
        result = check_deprecated_db_settings(None)
        assert result == []

    def test_warning_mentions_migration_target(
        self,
        mocker: MockerFixture,
    ) -> None:
        """Each warning hints at PAPERLESS_DB_OPTIONS as the migration target."""
        mocker.patch.dict(
            os.environ,
            {"PAPERLESS_DBSSLMODE": "require"},
            clear=True,
        )
        result = check_deprecated_db_settings(None)

        assert len(result) == 1
        assert "PAPERLESS_DB_OPTIONS" in result[0].hint

    def test_warning_message_identifies_var(
        self,
        mocker: MockerFixture,
    ) -> None:
        """The warning message (not just the hint) identifies the offending var."""
        mocker.patch.dict(
            os.environ,
            {"PAPERLESS_DBSSLCERT": "/path/to/cert.pem"},
            clear=True,
        )
        result = check_deprecated_db_settings(None)

        assert len(result) == 1
        assert "PAPERLESS_DBSSLCERT" in result[0].msg
# 1/7


# 3.1/1
# Тесты проверки языка OCR
class TestTesseractChecks:
    # Язык по умолчанию (eng) установлен - проверка проходит
    def test_default_language(self) -> None:
        check_default_language_available(None)

    # Язык не задан - предупреждение
    def test_no_language(self, settings: Settings) -> None:

        settings.OCR_LANGUAGE = ""

        msgs = check_default_language_available(None)

        assert len(msgs) == 1
        msg = msgs[0]

        assert (
            "No OCR language has been specified with PAPERLESS_OCR_LANGUAGE" in msg.msg
        )

    # Язык не установлен в tesseract - ошибка
    def test_invalid_language(
        self,
        settings: Settings,
        mocker: MockerFixture,
    ) -> None:

        settings.OCR_LANGUAGE = "ita"

        tesser_lang_mock = mocker.patch("paperless.checks.get_tesseract_langs")
        tesser_lang_mock.return_value = ["deu", "eng"]

        msgs = check_default_language_available(None)

        assert len(msgs) == 1
        msg = msgs[0]

        assert msg.level == ERROR
        assert "The selected ocr language ita is not installed" in msg.msg

    def test_multi_part_language(
        self,
        settings: Settings,
        mocker: MockerFixture,
    ) -> None:
        """
        GIVEN:
            - An OCR language which is multi part (ie chi-sim)
            - The language is correctly formatted
        WHEN:
            - Installed packages are checked
        THEN:
            - No errors are reported
        """

        settings.OCR_LANGUAGE = "chi_sim"

        tesser_lang_mock = mocker.patch("paperless.checks.get_tesseract_langs")
        tesser_lang_mock.return_value = ["chi_sim", "eng"]

        msgs = check_default_language_available(None)

        assert len(msgs) == 0

    def test_multi_part_language_bad_format(
        self,
        settings: Settings,
        mocker: MockerFixture,
    ) -> None:
        """
        GIVEN:
            - An OCR language which is multi part (ie chi-sim)
            - The language is correctly NOT formatted
        WHEN:
            - Installed packages are checked
        THEN:
            - No errors are reported
        """
        settings.OCR_LANGUAGE = "chi-sim"

        tesser_lang_mock = mocker.patch("paperless.checks.get_tesseract_langs")
        tesser_lang_mock.return_value = ["chi_sim", "eng"]

        msgs = check_default_language_available(None)

        assert len(msgs) == 1
        msg = msgs[0]

        assert msg.level == ERROR
        assert "The selected ocr language chi-sim is not installed" in msg.msg
# 3.1/1
