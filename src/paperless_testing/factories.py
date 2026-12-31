# файл 4/1
# 4/1
"""
Factory-boy factories for documents app models.
"""

# аннотации типов не вычисляются при загрузке модуля
from __future__ import annotations

# Sequence, Faker, LazyAttribute, Trait, Password (factory-boy)
import factory
# пользователь для UserFactory
from django.contrib.auth.models import User

# корреспондент для CorrespondentFactory (documents/models.py)
from documents.models import Correspondent
# документ для DocumentFactory
from documents.models import Document
# тип документа для DocumentTypeFactory
from documents.models import DocumentType
# MATCH_NONE по умолчанию у справочников
from documents.models import MatchingModel
# путь хранения для StoragePathFactory
from documents.models import StoragePath
# тег для TagFactory
from documents.models import Tag
# база фабрик (paperless_testing/typed_factory.py)
from paperless_testing.typed_factory import TypedModelFactory


# Корреспондент без правила сопоставления; тесты задают match и алгоритм сами
class CorrespondentFactory(TypedModelFactory[Correspondent]):
    class Meta:
        model = Correspondent

    name = factory.Sequence(lambda n: f"{factory.Faker('company')} {n}")
    match = ""
    matching_algorithm = MatchingModel.MATCH_NONE


# Тип документа без правила сопоставления
class DocumentTypeFactory(TypedModelFactory[DocumentType]):
    class Meta:
        model = DocumentType

    name = factory.Sequence(lambda n: f"{factory.Faker('bs')} {n}")
    match = ""
    matching_algorithm = MatchingModel.MATCH_NONE


# Обычный тег (не входящий) без правила сопоставления
class TagFactory(TypedModelFactory[Tag]):
    class Meta:
        model = Tag

    name = factory.Sequence(lambda n: f"{factory.Faker('word')} {n}")
    match = ""
    matching_algorithm = MatchingModel.MATCH_NONE
    is_inbox_tag = False


# Путь хранения с шаблоном "<имя>/{title}"
class StoragePathFactory(TypedModelFactory[StoragePath]):
    class Meta:
        model = StoragePath

    name = factory.Sequence(
        lambda n: f"{factory.Faker('file_path', depth=2, extension='')} {n}",
    )
    path = factory.LazyAttribute(lambda o: f"{o.name}/{{title}}")
    match = ""
    matching_algorithm = MatchingModel.MATCH_NONE


# Документ со случайными заголовком, суммой и текстом, без справочников
class DocumentFactory(TypedModelFactory[Document]):
    class Meta:
        model = Document

    title = factory.Faker("sentence", nb_words=4)
    checksum = factory.Faker("sha256")
    content = factory.Faker("paragraph")
    correspondent = None
    document_type = None
    storage_path = None


# Пользователь без пароля; трейты superuser и staff
class UserFactory(TypedModelFactory[User]):
    class Meta:
        model = User

    username = factory.Sequence(lambda n: f"user{n}")
    is_staff = False
    is_superuser = False
    # Hashing a real password costs about half a second per user, and no test
    # authenticates with its password. None gives the unusable password
    # create_user() gives.
    password = factory.django.Password(None)

    class Params:
        superuser = factory.Trait(is_staff=True, is_superuser=True)
        staff = factory.Trait(is_staff=True)
# 4/1
