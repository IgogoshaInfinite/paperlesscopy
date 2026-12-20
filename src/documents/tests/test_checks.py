# файл 2/2
# 2/2
# ожидаемый результат проверки
from django.core.checks import Error
# тип фикстуры mocker (pytest-mock)
from pytest_mock import MockerFixture

# проверяемая проверка (documents/checks.py)
from documents.checks import parser_check


# Проверка наличия парсеров в реестре
class TestParserCheck:
    # Текстовый парсер зарегистрирован - ошибок нет
    def test_returns_empty_when_parsers_present(self) -> None:
        assert parser_check(None) == []

    # Реестр подменён пустым - ошибка
    def test_returns_error_when_no_parsers(self, mocker: MockerFixture) -> None:
        mock_registry = mocker.patch(
            "documents.checks.get_parser_registry",
        ).return_value
        mock_registry.all_parsers.return_value = []

        assert parser_check(None) == [
            Error(
                "No parsers found. This is a bug. The consumer won't be "
                "able to consume any documents without parsers.",
            ),
        ]
# 2/2
