# файл 1/5
# 1/5
# аннотации типов не вычисляются при загрузке модуля
from __future__ import annotations

# HMAC-подпись сообщений
import hmac
# сериализация Python-объектов в байты
import pickle
# хеш-функция для подписи
from hashlib import sha256
# тип результата loads
from typing import Any

# SECRET_KEY - ключ подписи
from django.conf import settings

# длина подписи в начале сообщения (32 байта)
HMAC_SIZE = sha256().digest_size


class SignedPickleError(ValueError):
    """Raised when a signed pickle payload cannot be authenticated."""


# Ключ подписи из SECRET_KEY; вызывается из signed_pickle_dumps и signed_pickle_loads
def _get_signing_key() -> bytes:
    return settings.SECRET_KEY.encode()


# Объект в байты: подпись + pickle; регистрируется как сериализатор в paperless/celery.py
def signed_pickle_dumps(obj: object) -> bytes:
    data = pickle.dumps(obj, protocol=pickle.HIGHEST_PROTOCOL)
    signature = hmac.new(_get_signing_key(), data, sha256).digest()
    return signature + data


# Проверка подписи и распаковка; регистрируется как сериализатор в paperless/celery.py
def signed_pickle_loads(payload: bytes) -> Any:
    if len(payload) <= HMAC_SIZE:
        msg = "Signed-pickle payload too short"
        raise SignedPickleError(msg)

    signature = payload[:HMAC_SIZE]
    data = payload[HMAC_SIZE:]
    expected = hmac.new(_get_signing_key(), data, sha256).digest()
    if not hmac.compare_digest(signature, expected):
        msg = "Signed-pickle HMAC verification failed; payload may have been tampered with"
        raise SignedPickleError(msg)

    return pickle.loads(data)
# 1/5
