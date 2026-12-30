# файл 3.2/2
# 3.2/2
# разбор и классификация IP-адресов
import ipaddress
# разрешение имени хоста в адреса
import socket
# тип allowed_schemes и allowed_ports
from collections.abc import Collection
# тип результата validate_outbound_http_url
from urllib.parse import ParseResult
# разбор URL
from urllib.parse import urlparse

# Ranges ipaddress does not report as private, but which routinely front
# internal infrastructure.
_NON_PUBLIC_NETWORKS = (
    # RFC 6598 shared address space: ISP CGNAT, and the default pod/service
    # CIDR on several managed Kubernetes offerings.
    ipaddress.ip_network("100.64.0.0/10"),
    # RFC 6052 NAT64 well-known prefix: 64:ff9b::7f00:1 is 127.0.0.1 wherever
    # a NAT64 gateway exists.
    ipaddress.ip_network("64:ff9b::/96"),
)


# True, если адрес публичный; вызывает validate_outbound_http_url
def is_public_ip(ip: str | int) -> bool:
    try:
        obj = ipaddress.ip_address(ip)
        return not (
            obj.is_private
            or obj.is_loopback
            or obj.is_link_local
            or obj.is_multicast
            or obj.is_unspecified
            or any(obj in network for network in _NON_PUBLIC_NETWORKS)
        )
    except ValueError:  # pragma: no cover
        return False


# Все IP хоста; ValueError, если имя не разрешилось; вызывает validate_outbound_http_url
def resolve_hostname_ips(hostname: str) -> list[str]:
    try:
        addr_info = socket.getaddrinfo(hostname, None)
    except socket.gaierror as e:
        raise ValueError(f"Could not resolve hostname: {hostname}") from e

    ips = [info[4][0] for info in addr_info if info and info[4]]
    if not ips:
        raise ValueError(f"Could not resolve hostname: {hostname}")
    return ips


# Проверка исходящего адреса; вызывает RemoteDocumentParser._azure_ai_vision_parse (paperless/parsers/remote.py)
def validate_outbound_http_url(
    url: str,
    *,
    allowed_schemes: Collection[str] = ("http", "https"),
    allowed_ports: Collection[int] | None = None,
    allow_internal: bool = False,
) -> ParseResult:
    parsed = urlparse(url)
    scheme = parsed.scheme.lower()

    if scheme not in allowed_schemes or not parsed.hostname:
        raise ValueError("Invalid URL scheme or hostname.")

    default_port = 443 if scheme == "https" else 80
    try:
        port = parsed.port or default_port
    except ValueError as e:
        raise ValueError("Invalid URL scheme or hostname.") from e

    if allowed_ports and port not in allowed_ports:
        raise ValueError("Destination port not permitted.")

    if not allow_internal:
        for ip_str in resolve_hostname_ips(parsed.hostname):
            if not is_public_ip(ip_str):
                raise ValueError(
                    f"Connection blocked: {parsed.hostname} resolves to a non-public address",
                )

    return parsed
# 3.2/2
