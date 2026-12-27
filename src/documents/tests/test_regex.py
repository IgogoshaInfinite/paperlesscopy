# файл 3.1/6
# 3.1/6
# скомпилированный шаблон для safe_regex_finditer
import regex
# MATCH_REGEX_TIMEOUT_SECONDS
from django.conf import settings
# тип фикстуры mocker
from pytest_mock import MockerFixture

# тестируемые части (documents/regex.py)
from documents.regex import safe_regex_finditer


# Предел времени берётся из настроек
def test_regex_timeout_uses_configured_setting() -> None:
    from documents.regex import REGEX_TIMEOUT_SECONDS

    assert REGEX_TIMEOUT_SECONDS == settings.MATCH_REGEX_TIMEOUT_SECONDS


# Поиск с пределом времени: совпадения, пусто, остановка по timeout
class TestSafeRegexFinditer:
    def test_yields_matches(self) -> None:
        pattern = regex.compile(r"\d+")
        matches = list(safe_regex_finditer(pattern, "a1b22c333"))
        assert [m.group() for m in matches] == ["1", "22", "333"]

    def test_no_matches(self) -> None:
        pattern = regex.compile(r"\d+")
        assert list(safe_regex_finditer(pattern, "abcdef")) == []

    def test_timeout_stops_iteration(self, mocker: MockerFixture) -> None:
        mock_pattern = mocker.MagicMock()
        mock_pattern.finditer.side_effect = TimeoutError
        mock_pattern.pattern = r"\d+"
        assert list(safe_regex_finditer(mock_pattern, "test")) == []
# 3.1/6
