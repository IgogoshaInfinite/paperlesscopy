# файл 3.2/2
# 3.2/2
# параметризация
import pytest

# проверяемая функция (paperless/network.py)
from paperless.network import is_public_ip


# Частные, служебные, CGNAT и NAT64 адреса - не публичные
@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.5",
        "169.254.169.254",
        "::1",
        "fc00::1",
        "fe80::1",
        # RFC 6598 shared address space, incl. both edges of the /10
        "100.64.0.0",
        "100.64.0.1",
        "100.127.255.255",
        # RFC 6052 NAT64 well-known prefix, embedding 127.0.0.1 and 10.0.0.5
        "64:ff9b::7f00:1",
        "64:ff9b::a00:5",
    ],
)
def test_is_public_ip_blocks_non_public_addresses(address):
    assert not is_public_ip(address)


# Публичные адреса и соседние с границами диапазонов - публичные
@pytest.mark.parametrize(
    "address",
    [
        "8.8.8.8",
        "142.250.185.196",
        "2606:4700:4700::1111",
        # just outside the ranges above, must stay reachable
        "100.63.255.255",
        "100.128.0.0",
        "64:ff9a::1",
        "64:ff9c::1",
    ],
)
def test_is_public_ip_allows_public_addresses(address):
    assert is_public_ip(address)
# 3.2/2
