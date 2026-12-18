"""Opens a submitted URL from the server. Built so that it cannot be used to reach internal systems."""

import ipaddress
import socket
from urllib.parse import urlsplit

import httpx

from .engine.types import UrlProbe


def _public_address(host: str, port: int) -> str:
    """Resolves the host and returns an address, but only if every address is on the public internet."""
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    addresses = [str(info[4][0]) for info in infos]
    for address in addresses:
        ip = ipaddress.ip_address(address)
        mapped = ip.ipv4_mapped if isinstance(ip, ipaddress.IPv6Address) else None
        if not (mapped or ip).is_global or ip.is_multicast:
            raise PermissionError("The address is not public.")
    if not addresses:
        raise OSError("No address found.")
    # Many hosts have no IPv6 route, so prefer IPv4.
    return min(addresses, key=lambda address: ":" in address)


def probe_url(url: str, timeout: float, transport: httpx.BaseTransport | None = None) -> UrlProbe:
    """Sends one GET request. Does not follow redirects and does not read the page."""
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").encode("idna").decode()
        port = parts.port or 443
    except (ValueError, UnicodeError):
        return UrlProbe(ok=False, detail="The URL is not valid.")
    if parts.scheme != "https" or not host or port != 443:
        return UrlProbe(ok=False, detail="Only https URLs on the standard port are checked.")
    try:
        address = _public_address(host, port)
    except PermissionError:
        return UrlProbe(ok=False, detail="The URL does not point to a public address, so it was not opened.")
    except OSError:
        return UrlProbe(ok=False, detail="The host name could not be found.")

    # Connect to the address that was just checked, so a second DNS answer cannot redirect the request.
    literal = f"[{address}]" if ":" in address else address
    headers = {"Host": host, "User-Agent": "done-checker/1.0", "Accept-Encoding": "identity"}
    try:
        target = httpx.URL(url).copy_with(host=literal, fragment=None)
        with (
            httpx.Client(
                timeout=timeout, follow_redirects=False, trust_env=False, transport=transport
            ) as client,
            client.stream("GET", target, headers=headers, extensions={"sni_hostname": host}) as response,
        ):
            code = response.status_code
    except (httpx.HTTPError, httpx.InvalidURL):
        return UrlProbe(ok=False, detail="The server did not answer in time or the connection failed.")
    if 200 <= code < 300:
        return UrlProbe(ok=True, status_code=code, detail=f"This server opened the URL and got HTTP {code}.")
    if 300 <= code < 400:
        return UrlProbe(
            ok=False, detail=f"The URL redirects (HTTP {code}). Submit the final URL so it can be checked."
        )
    return UrlProbe(ok=False, status_code=code, detail=f"This server opened the URL and got HTTP {code}.")
