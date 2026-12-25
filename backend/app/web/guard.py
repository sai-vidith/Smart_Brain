"""Decides whether Axon may open an address.

Axon opens links that strangers paste in. Without this check, someone could
paste http://169.254.169.254/ and read our own cloud credentials (an SSRF
attack). The rule: only public IP addresses, only the normal web ports.
"""

import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit

from app.config import settings

ALLOWED_PORTS = {80, 443}
# IPv6 ranges that hide an IPv4 address inside, which could be a private one.
TUNNELS = [ipaddress.ip_network(n) for n in ("64:ff9b::/96", "64:ff9b:1::/48", "2002::/16", "2001::/32")]


class Blocked(Exception):
    """The address is not one Axon may open."""


def is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if ip.version == 6 and any(ip in net for net in TUNNELS):
        return False
    return ip.is_global and not ip.is_multicast


async def resolve(host: str, port: int) -> str:
    """Return one checked IP address for host, or raise Blocked.

    Callers must connect to the returned IP, not to the name. Looking the name
    up a second time could give a different, private answer (DNS rebinding).
    """
    host = host.strip("[]").rstrip(".").lower()
    allowed_here = f"{host}:{port}" in settings.allow_private
    if port not in ALLOWED_PORTS and not allowed_here:
        raise Blocked(f"port {port} is not allowed")
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as error:
        raise Blocked(f"could not find {host}") from error
    addresses = [info[4][0] for info in infos]
    # One private answer is enough to refuse the name.
    if not allowed_here and not all(is_public(a) for a in addresses):
        raise Blocked(f"{host} points to a private network")
    return addresses[0]


def parse_url(url: str) -> tuple[str, str, int]:
    """Return (clean url, host, port) for a web link, or raise Blocked."""
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    try:
        parts = urlsplit(url)
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError as error:
        raise Blocked("that is not a valid link") from error
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise Blocked("only http and https links work")
    if parts.username or parts.password:
        raise Blocked("links with a password in them are not allowed")
    return url, parts.hostname, port


async def check_url(url: str) -> str:
    clean, host, port = parse_url(url)
    await resolve(host, port)
    return clean


def same_site(url: str, home: str) -> bool:
    """True if url is on home's host or a subdomain of it ("www." is ignored)."""
    try:
        a = (urlsplit(url).hostname or "").removeprefix("www.")
        b = (urlsplit(home).hostname or "").removeprefix("www.")
    except ValueError:
        return False
    return bool(b) and (a == b or a.endswith("." + b))
