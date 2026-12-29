"""Additional DNS guard for opt-in audit tools; application retrieval uses a fixed endpoint allowlist."""
import ipaddress
import socket
from urllib.parse import urlsplit
from app.utils.job_filters import validated_url


def public_target(url, resolver=socket.getaddrinfo):
    if not validated_url(url) or urlsplit(url).scheme != "https":
        return False
    try:
        addresses = resolver(urlsplit(url).hostname,443,type=socket.SOCK_STREAM)
        return bool(addresses) and all(ipaddress.ip_address(row[4][0]).is_global for row in addresses)
    except (OSError,ValueError):
        return False
