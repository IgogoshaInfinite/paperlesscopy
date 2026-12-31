# файл 4/1
# 4/1
# маркер django_db
import pytest

# корреспондент (documents/models.py)
from documents.models import Correspondent
# документ (documents/models.py)
from documents.models import Document
# фабрика корреспондента (paperless_testing/factories.py)
from paperless_testing.factories import CorrespondentFactory
# фабрика документа (paperless_testing/factories.py)
from paperless_testing.factories import DocumentFactory


# Связь документа с корреспондентом
@pytest.mark.django_db
class TestDocument:
    # Удаление корреспондента не удаляет документ (on_delete=SET_NULL)
    def test_correspondent_deletion_does_not_cascade(self) -> None:
        assert Correspondent.objects.count() == 0
        correspondent = CorrespondentFactory.create()
        assert Correspondent.objects.count() == 1

        assert Document.objects.count() == 0
        DocumentFactory.create(correspondent=correspondent)
        assert Document.objects.count() == 1
        assert Document.objects.first().correspondent is not None

        correspondent.delete()
        assert Correspondent.objects.count() == 0
        assert Document.objects.count() == 1
        assert Document.objects.first().correspondent is None
# 4/1
