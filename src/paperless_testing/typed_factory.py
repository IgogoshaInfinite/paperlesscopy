# файл 4/1
# 4/1
"""
A DjangoModelFactory base whose calls are typed as the model they build.
"""

# аннотации типов не вычисляются при загрузке модуля
from __future__ import annotations

# __new__ ниже только для проверки типов
from typing import TYPE_CHECKING
# аргументы фабрики любого типа
from typing import Any
# тип модели, которую строит фабрика
from typing import TypeVar

# фабрика моделей Django (factory-boy)
from factory.django import DjangoModelFactory

T = TypeVar("T")


# База фабрик paperless_testing/factories.py: вызов фабрики типизирован как модель
class TypedModelFactory(DjangoModelFactory[T]):
    if TYPE_CHECKING:
        # factory-boy leaves Factory() unannotated, so mypy takes it to build a
        # factory instance. At runtime it builds the model.
        def __new__(cls, *args: Any, **kwargs: Any) -> T: ...  # type: ignore[misc]
# 4/1
